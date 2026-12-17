"""ElevenLabs voiceover for the IWAN reel.

    python3 tts.py voices                         # list Arabic male voices from the shared library (+ your own)
    python3 tts.py add <public_owner_id> <voice_id> <name>   # add a library voice to your account
    python3 tts.py sample <voice_id> [model]      # short test line -> out/voice/sample-<voice_id>.mp3
    python3 tts.py narrate <voice_id> [model]     # full script -> out/voice/narration.mp3 + alignment.json
    python3 tts.py design                         # Voice Design (works on the free plan): 3 Levantine male previews
    python3 tts.py save <generated_voice_id> <name>   # keep one designed preview as a voice in your account

The API key is never stored here: requests go out without it and the session's network proxy adds it.
"""
import base64
import json
import os
import sys

import requests

API = "https://api.elevenlabs.io"
HERE = os.path.dirname(os.path.abspath(__file__))
VDIR = os.path.join(HERE, "out", "voice")
os.makedirs(VDIR, exist_ok=True)
S = requests.Session()
S.headers["xi-api-key"] = "injected-by-proxy"  # placeholder; the proxy replaces it with the real key

# Spoken version of the script (Levantine spelling, a few harakat to steer pronunciation).
SCRIPT = """إيوان مش مكان بتروح عليه عشان تتعلّم... على الأقل، مش بالمعنى اللي بتفكّر فيه.
إيوان بدأت من سؤال بسيط... ليش في ناس معها شهادات، وبتعرف معلومات كتير، بس لما تيجي تواجه سوق العمل، بتكتشف إنها لسّه مش جاهزة؟
وليش التعليم صار أحيانًا عبارة عن ساعات فيديو، امتحان، وشهادة... بدل ما يكون تجربة بتغيّر من قدراتك؟
من هون إجِت إيوان.
مش عشان نضيف دورة جديدة لقائمة دوراتك، لكن عشان نبني تجربة تعليمية مختلفة... تبدأ بالمعرفة، وتمرّ بالتجربة، وتنتهي بقدرتك على الإنجاز.
من التكنولوجيا والأمن السيبراني، للأعمال والإدارة والتسويق... بنجمع أهل المعرفة والخبرة، وبنحوّل خبراتهم لمسارات تعليمية إلها معنى.
إيوان مش بس شو بتتعلّم... إيوان شو بتقدر تعمل باللي تعلّمته.
IWAN. Gather. Practise. Advance."""

SAMPLE = "إيوان مش مكان بتروح عليه عشان تتعلّم... على الأقل، مش بالمعنى اللي بتفكّر فيه."


def check(r):
    if r.status_code >= 400:
        raise SystemExit(f"HTTP {r.status_code}: {r.text[:600]}")
    return r


def cmd_voices():
    out = []
    for params in ({"language": "ar", "gender": "male", "page_size": 100, "sort": "usage_character_count_1y"},
                   {"language": "ar", "gender": "male", "page_size": 100}):
        r = S.get(f"{API}/v1/shared-voices", params=params, timeout=60)
        if r.status_code < 400:
            out = r.json().get("voices", [])
            break
    else:
        check(r)
    lev = ("levant", "jordan", "leban", "syria", "palestin", "shami")
    rows = []
    for v in out:
        acc = (v.get("accent") or "") + " " + (v.get("locale") or "") + " " + (v.get("description") or "")
        rows.append({
            "levantine": any(k in acc.lower() for k in lev),
            "name": v.get("name"), "accent": v.get("accent"), "locale": v.get("locale"), "age": v.get("age"),
            "use_case": v.get("use_case"), "descriptive": v.get("descriptive"),
            "usage_1y": v.get("usage_character_count_1y"), "cloned": v.get("cloned_by_count"),
            "free_users_allowed": v.get("free_users_allowed"),
            "public_owner_id": v.get("public_owner_id"), "voice_id": v.get("voice_id"),
            "description": (v.get("description") or "")[:140],
        })
    rows.sort(key=lambda x: (not x["levantine"], -(x["usage_1y"] or 0)))
    json.dump(rows, open(os.path.join(VDIR, "shared-voices.json"), "w"), ensure_ascii=False, indent=1)
    for x in rows[:25]:
        print(f"{'LEV ' if x['levantine'] else '    '}{x['name']!s:28} {x['accent']!s:14} {x['locale']!s:7} {x['age']!s:12} "
              f"{x['use_case']!s:22} usage={x['usage_1y']} cloned={x['cloned']} id={x['voice_id']} owner={x['public_owner_id']}")
    mine = check(S.get(f"{API}/v1/voices", timeout=60)).json().get("voices", [])
    print("\nYour voices:", ", ".join(f"{v['name']} ({v['voice_id']})" for v in mine))


def cmd_add(owner, vid, name):
    r = S.post(f"{API}/v1/voices/add/{owner}/{vid}", json={"new_name": name}, timeout=60)
    print(r.status_code, r.text[:400])


def tts(voice_id, text, model, out_mp3, timestamps=True):
    body = {"text": text, "model_id": model}
    if model == "eleven_v3":
        body["voice_settings"] = {"stability": 0.5, "similarity_boost": 0.8, "use_speaker_boost": True}
        body["language_code"] = "ar"
    else:
        body["voice_settings"] = {"stability": 0.42, "similarity_boost": 0.8, "style": 0.28, "use_speaker_boost": True,
                                  "speed": float(os.environ.get("XI_SPEED", "1.0"))}
    path = f"/v1/text-to-speech/{voice_id}" + ("/with-timestamps" if timestamps else "")
    for fmt in ("mp3_44100_128",) if os.environ.get("XI_FREE") else ("mp3_44100_192", "mp3_44100_128"):
        r = S.post(API + path, params={"output_format": fmt}, json=body, timeout=300)
        if r.status_code < 400:
            break
        if "language_code" in body and "language" in r.text.lower():
            body.pop("language_code")
            r = S.post(API + path, params={"output_format": fmt}, json=body, timeout=300)
            if r.status_code < 400:
                break
        print(f"  {fmt}: HTTP {r.status_code} {r.text[:200]}")
    check(r)
    if timestamps:
        d = r.json()
        open(out_mp3, "wb").write(base64.b64decode(d["audio_base64"]))
        return d.get("alignment") or d.get("normalized_alignment")
    open(out_mp3, "wb").write(r.content)
    return None


def cmd_sample(voice_id, model="eleven_v3"):
    out = os.path.join(VDIR, f"sample-{voice_id}.mp3")
    tts(voice_id, SAMPLE, model, out, timestamps=False)
    print("wrote", out)


def cmd_narrate(voice_id, model="eleven_v3"):
    out = os.path.join(VDIR, "narration.mp3")
    try:
        al = tts(voice_id, SCRIPT, model, out)
    except SystemExit as e:
        if model != "eleven_v3":
            raise
        print("eleven_v3 failed, falling back to eleven_multilingual_v2:", e)
        model = "eleven_multilingual_v2"
        al = tts(voice_id, SCRIPT, model, out)
    json.dump({"model": model, "voice_id": voice_id, "text": SCRIPT, "alignment": al},
              open(os.path.join(VDIR, "alignment.json"), "w"), ensure_ascii=False)
    print(f"wrote {out} ({model}), {len(al['characters'])} aligned chars, ends at {al['character_end_times_seconds'][-1]:.2f}s")


DESIGN_PROMPT = ("A middle-aged Levantine Arab man from Amman, Jordan, with a warm, deep and confident voice and a "
                 "natural Jordanian-Palestinian Shami accent. He speaks colloquial Levantine Arabic like a professional "
                 "brand narrator for an inspiring social media video: clear, calm, persuasive. Studio-quality recording.")
DESIGN_TEXT = ("إيوان مش مكان بتروح عليه عشان تتعلّم... على الأقل، مش بالمعنى اللي بتفكّر فيه. "
               "إيوان بدأت من سؤال بسيط... ليش في ناس معها شهادات، وبتعرف معلومات كتير، بس لما تيجي تواجه سوق العمل، "
               "بتكتشف إنها لسّه مش جاهزة؟")


def cmd_design():
    body = {"voice_description": DESIGN_PROMPT, "model_id": "eleven_ttv_v3", "text": DESIGN_TEXT, "guidance_scale": 5}
    r = S.post(f"{API}/v1/text-to-voice/design", json=body, timeout=300)
    if r.status_code >= 400:
        print("design (v3) failed:", r.status_code, r.text[:300])
        body = {"voice_description": DESIGN_PROMPT, "text": DESIGN_TEXT}
        r = check(S.post(f"{API}/v1/text-to-voice/create-previews", json=body, timeout=300))
    previews = r.json()["previews"]
    meta = []
    for i, p in enumerate(previews, 1):
        b64 = p.get("audio_base_64") or p.get("audio_base64")
        f = os.path.join(VDIR, f"design-{i}.mp3")
        open(f, "wb").write(base64.b64decode(b64))
        meta.append({"file": f, "generated_voice_id": p["generated_voice_id"], "duration": p.get("duration_secs")})
        print(f"preview {i}: {p['generated_voice_id']}  {p.get('duration_secs')}s -> {f}")
    json.dump(meta, open(os.path.join(VDIR, "design.json"), "w"), indent=1)


def cmd_save(gid, name):
    r = check(S.post(f"{API}/v1/text-to-voice", json={"voice_name": name, "voice_description": DESIGN_PROMPT,
                                                       "generated_voice_id": gid}, timeout=120))
    print("saved voice_id:", r.json()["voice_id"])


if __name__ == "__main__":
    a = sys.argv[1:]
    {"voices": cmd_voices, "add": cmd_add, "sample": cmd_sample, "narrate": cmd_narrate,
     "design": cmd_design, "save": cmd_save}[a[0]](*a[1:])
