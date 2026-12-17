import base64, csv, datetime, json, math, os, random, subprocess, sys, time, urllib.request
from PIL import Image, ImageDraw, ImageFont

T_CSV = "quote_tracker.csv"
VOICE = "yjhmV9bIxNcqo19s7CHd"
CAPTION = "What would you change after hearing this? #hardtruths #selfawareness #selfreflection #mindset #parkour"

def load():
    with open(T_CSV, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def save(rows):
    with open(T_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)

def api(url, body, headers):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "autoposter", **headers})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)

def narrate(text):
    r = api(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}/with-timestamps",
            {"text": text, "model_id": "eleven_multilingual_v2"}, {"xi-api-key": os.environ["ELEVENLABS_API_KEY"]})
    open("voice.mp3", "wb").write(base64.b64decode(r["audio_base64"]))
    a = r["alignment"]; words = []; cur = ""; start = end = 0
    for c, s, e in zip(a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]):
        if c.isspace():
            if cur: words.append((cur, start + .8)); cur = ""
        else:
            if not cur: start = s
            cur += c; end = e
    if cur: words.append((cur, start + .8))
    assert [w for w, _ in words] == text.split(), "narration text mismatch"
    return words, end

def layout(words):
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    path = subprocess.check_output(["fc-match", "-f", "%{file}", "DejaVu Sans:bold"]).decode()
    for size in range(58, 30, -2):
        f = ImageFont.truetype(path, size); x = 0; y = 220; pos = []
        for w, _ in words:
            wl = draw.textlength(w, font=f)
            if x and x + wl > 800: x = 0; y += int(size * 1.35)
            pos.append((100 + x, y)); x += wl + draw.textlength(" ", font=f)
            if w.endswith((".", "?", "!")): x = 0; y += int(size * 1.9)
        if pos[-1][1] + size < 1100: return f, size, pos
    raise SystemExit("quote does not fit")

def render(words, speech, out):
    f, size, pos = layout(words)
    total = speech + 3.2; S = 360; random.seed(out)
    plats = []; px = -100; h = 1500
    while px < S * (total + 3):
        n = random.randint(240, 420); plats.append((px, px + n, h))
        px += n + random.randint(130, 210); h = random.choice([1380, 1440, 1500, 1560])
    sky = Image.new("RGB", (1080, 1920)); d = ImageDraw.Draw(sky)
    for i in range(1920):
        k = i / 1920; d.line([(0, i), (1080, i)], fill=(int(20 + 90 * k), int(18 + 40 * k), int(55 + 60 * k)))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", "30", "-i", "-",
        "-i", "voice.mp3", "-filter_complex", "[1:a]loudnorm=I=-15:TP=-1.5,adelay=800:all=1,apad[a]", "-map", "0:v", "-map", "[a]",
        "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000",
        "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for n in range(int(total * 30)):
        t = n / 30; cam = t * S; im = sky.copy(); d = ImageDraw.Draw(im)
        fy, air, u = 1500, False, 0
        for i, (a, b, h) in enumerate(plats):
            for bx in range(a, b, 60):
                X = bx - cam + 300; R = min(X + 60, b - cam + 300)
                if -60 < X < 1080 and R > X + 6:
                    d.rectangle([X, h, R, h + 60], fill=(70, 205, 170), outline=(20, 70, 70), width=3)
                    d.rectangle([X, h + 60, R, h + 120], fill=(150, 90, 140), outline=(70, 35, 75), width=3)
            if a <= cam <= b: fy = h
            elif i + 1 < len(plats) and b < cam < plats[i + 1][0]:
                u = (cam - b) / (plats[i + 1][0] - b); air = True
                fy = h + (plats[i + 1][2] - h) * u - 680 * u * (1 - u)
        s = 0 if air else math.sin(t * 22) * 28
        for dx in (-s, s):
            d.line([(300, fy - 45), (300 + dx, fy - (22 if air else 0))], fill=(40, 35, 60), width=18)
        body = Image.new("RGBA", (100, 100)); bd = ImageDraw.Draw(body)
        bd.rounded_rectangle([14, 14, 86, 86], 14, fill=(255, 140, 60), outline=(60, 25, 20), width=5)
        for ex in (52, 70): bd.rectangle([ex, 32, ex + 10, 48], fill=(30, 20, 30))
        if air: body = body.rotate(-360 * u)
        im.paste(body, (250, int(fy - 130)), body)
        for i, ((w, a), (x, y)) in enumerate(zip(words, pos)):
            on = a <= t < (words[i + 1][1] if i + 1 < len(words) else a + .6)
            if on: d.rounded_rectangle([x - 8, y - 6, x + d.textlength(w, font=f) + 8, y + size + 10], 14, fill=(255, 214, 70))
            d.text((x, y), w, font=f, fill=(30, 18, 45) if on else (255, 255, 255), stroke_width=0 if on else 4, stroke_fill=(15, 10, 30))
        p.stdin.write(im.tobytes())
    p.stdin.close(); assert p.wait() == 0
    subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-f", "null", "-"], check=True)

def buffer(query, variables=None):
    r = api("https://api.buffer.com", {"query": query, "variables": variables or {}},
            {"Authorization": "Bearer " + os.environ["BUFFER_API_KEY"]})
    if r.get("errors"): raise RuntimeError(r["errors"])
    return r["data"]

def channel():
    for org in buffer("{ account { organizations { id } } }")["account"]["organizations"]:
        q = "query($i: ChannelsInput!) { channels(input: $i) { id service } }"
        for c in buffer(q, {"i": {"organizationId": org["id"]}})["channels"]:
            if c["service"] == "tiktok": return c["id"]
    raise RuntimeError("no TikTok channel in Buffer")

def publish(url):
    q = """mutation($i: CreatePostInput!) { createPost(input: $i) {
      ... on PostActionSuccess { post { id } } ... on MutationError { message } } }"""
    r = buffer(q, {"i": {"channelId": channel(), "text": CAPTION, "schedulingType": "automatic", "mode": "shareNow",
        "assets": [{"video": {"url": url}}], "metadata": {"tiktok": {"isAiGenerated": True}}}})["createPost"]
    if "post" not in r: raise RuntimeError(r.get("message"))
    pid = r["post"]["id"]
    for _ in range(60):
        time.sleep(15)
        st = buffer("query($i: PostInput!) { post(input: $i) { status } }", {"i": {"id": pid}})["post"]["status"]
        if st == "sent": return pid
        if st == "error": raise RuntimeError("Buffer reported an error for post " + pid)
    raise RuntimeError("timed out; check Buffer before retrying post " + pid)

if __name__ == "__main__":
    step = sys.argv[1]; rows = load()
    if step == "render":
        if any(r["status"] == "IN_PROGRESS" for r in rows):
            sys.exit("A quote is IN_PROGRESS. Check Buffer, then fix the tracker.")
        row = next(r for r in rows if r["status"] == "PENDING")
        out = f"{row['quote_id']}_quote-video.mp4"
        render(*narrate(row["quote_text"]), out)
        json.dump({"id": row["quote_id"], "file": out}, open("job.json", "w"))
    else:
        job = json.load(open("job.json"))
        row = next(r for r in rows if r["quote_id"] == job["id"])
        if step == "claim":
            row["status"] = "IN_PROGRESS"
        else:
            url = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/{job['id']}/{job['file']}"
            try:
                pid = publish(url)
                row.update(status="USED", video_filename=job["file"], notes="Posted via Buffer " + pid,
                           created_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
            except Exception as e:
                row.update(status="FAILED", notes=str(e)[:300]); save(rows); raise
        save(rows)
