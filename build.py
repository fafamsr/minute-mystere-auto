#!/usr/bin/env python3
"""Minute Mystère — vertical video renderer using neural French voices."""
from __future__ import annotations
import asyncio, json, os, re, subprocess, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ROOT=Path(__file__).resolve().parent
WORK=ROOT/".video_work"; WORK.mkdir(exist_ok=True)
SCRIPT=ROOT/"script.txt"; LOGO=ROOT/"minute-mystere-logo.jpg"; OUTPUT=ROOT/"output.mp4"
META=ROOT/"script_metadata.json"
UA="MinuteMystere/2.0 (Wikimedia Commons attribution)"
RUN=int(os.getenv("GITHUB_RUN_NUMBER","1"))
VOICE="fr-FR-VivienneMultilingualNeural" if RUN%2 else "fr-FR-RemyMultilingualNeural"
W,H,FPS=1080,1920,30
PAUSE=0.16

def run(cmd, **kwargs):
    subprocess.run(cmd,check=True,**kwargs)

def duration(path):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
      "-of","default=noprint_wrappers=1:nokey=1",str(path)],text=True).strip())

def get_sentences():
    if not SCRIPT.exists(): raise SystemExit("script.txt introuvable.")
    text=SCRIPT.read_text(encoding="utf-8-sig")
    text=re.sub(r"(?m)^\s*#+\s*","",text)
    text=re.sub(r"\s+"," ",text).strip()
    parts=[x.strip() for x in re.split(r"(?<=[.!?…])\s+",text) if x.strip()]
    return parts

def tts(text,path):
    mp3=path.with_suffix(".mp3")
    run(["edge-tts","--voice",VOICE,"--rate=-4%","--volume=+0%","--text",text,"--write-media",str(mp3)],timeout=180)
    run(["ffmpeg","-v","error","-y","-i",str(mp3),"-ar","22050","-ac","1","-c:a","pcm_s16le",str(path)],timeout=180)
    mp3.unlink(missing_ok=True)

def srt_time(seconds):
    ms=max(0,int(round(seconds*1000))); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def caption_chunks(sentence,max_words=6,max_chars=34):
    chunks=[]; cur=[]
    for word in sentence.split():
        if cur and (len(cur)>=max_words or len(" ".join(cur+[word]))>max_chars):
            chunks.append(" ".join(cur)); cur=[]
        cur.append(word)
    if cur: chunks.append(" ".join(cur))
    return chunks

def make_srt(sentences,durations):
    path=WORK/"captions.srt"; cursor=0.0; idx=1
    with path.open("w",encoding="utf-8") as f:
        for sentence,sec in zip(sentences,durations):
            chunks=caption_chunks(sentence)
            weights=[max(1,len(re.sub(r"\W","",x))) for x in chunks]; total=sum(weights); local=cursor
            for chunk,weight in zip(chunks,weights):
                part=sec*weight/total
                f.write(f"{idx}\n{srt_time(local)} --> {srt_time(local+part)}\n{chunk}\n\n")
                idx+=1; local+=part
            cursor+=sec
    return path

def read_meta():
    try: return json.loads(META.read_text(encoding="utf-8"))
    except Exception: return {"topic":"Minute Mystère"}

def download(url):
    req=urllib.request.Request(url,headers={"User-Agent":UA})
    with urllib.request.urlopen(req,timeout=60) as r: return r.read()

def commons_search(query,limit=6):
    params=urllib.parse.urlencode({"action":"query","generator":"search","gsrsearch":"filetype:bitmap "+query,
      "gsrnamespace":6,"gsrlimit":limit,"prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":1400,"format":"json"})
    data=json.loads(download("https://commons.wikimedia.org/w/api.php?"+params).decode("utf-8"))
    return data.get("query",{}).get("pages",{})

def text_terms(text):
    stop=set("alors après avant avec dans depuis elle elles encore entre être fait faire fois il ils leur leurs mais même moins moi mon ne nos notre nous on ou par pas plus pour pourquoi quand que qui quoi sa sans se ses son sont sous sur ta te tes ton très tu un une des du de le la les l et est au aux ce cette ces comme donc où".split())
    tokens=re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9'-]+",text)
    out=[]
    for t in tokens:
        n=t.lower().strip("'-")
        if len(n)>=4 and n not in stop and n not in [x.lower() for x in out]: out.append(t)
    return " ".join(out[:7]) or "archive historique"

def get_images(topic,sentences):
    images=[]; credits=[]; seen=set()
    queries=[topic]
    for s in sentences:
        q=text_terms(s)
        if q not in queries: queries.append(q)
    for query in queries[:7]:
        try: pages=commons_search(query,6)
        except Exception as e: print("Commons search:",e); continue
        for p in pages.values():
            info=(p.get("imageinfo") or [{}])[0]; url=info.get("thumburl") or info.get("url")
            if not url or url in seen or not re.search(r"\.(jpe?g|png|webp)(\?|$)",url,re.I): continue
            raw=WORK/f"commons_{len(images):02d}.img"; jpg=WORK/f"image_{len(images):02d}.jpg"
            try:
                raw.write_bytes(download(url))
                run(["ffmpeg","-v","error","-y","-i",str(raw),"-frames:v","1","-vf","scale=1600:-2:force_original_aspect_ratio=decrease","-q:v","2",str(jpg)])
                raw.unlink(missing_ok=True)
                md=info.get("extmetadata",{})
                def val(k,d): return re.sub(r"<[^>]*>","",str(md.get(k,{}).get("value",d))).replace("\n"," ").strip()
                credits.append(f"{p.get('title','Commons image')} | {val('Artist','Auteur non indiqué')} | {val('LicenseShortName','Licence non indiquée')} | {info.get('descriptionurl','')}")
                images.append(jpg); seen.add(url); break
            except Exception as e:
                raw.unlink(missing_ok=True); print("Image ignorée:",e)
        time.sleep(0.25)
    (ROOT/"credits.txt").write_text("Images Wikimedia Commons utilisées. Respecter les licences et attributions.\n\n"+("\n".join(credits) if credits else "Aucune image pertinente récupérée; fond typographique utilisé.")+"\n",encoding="utf-8")
    return images,queries

def fallback_card(topic,index):
    path=WORK/f"fallback_{index:03d}.jpg"
    im=Image.new("RGB",(W,H),(13,23,37)); d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,12),fill=(135,160,185))
    font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",54)
    small=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",28)
    lines=[]; cur=""
    for word in topic.split():
        if len(cur+" "+word)>24 and cur: lines.append(cur); cur=word
        else: cur=(cur+" "+word).strip()
    if cur: lines.append(cur)
    y=H//2-len(lines)*40
    for line in lines: d.text((W//2,y),line,font=font,fill=(220,228,237),anchor="mm"); y+=85
    d.text((W//2,H-220),"MINUTE MYSTÈRE",font=small,fill=(155,175,195),anchor="mm")
    im.save(path); return path

def scene_clip(image,seconds,index):
    path=WORK/f"scene_{index:03d}.mp4"; seconds=max(1.0,seconds)
    frames=max(30,int(seconds*FPS))
    zoom="min(1+0.00028*on,1.045)" if index%2==0 else "max(1.045-0.00028*on,1.0)"
    vf=("scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
        f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,"
        "setsar=1,eq=contrast=1.04:saturation=0.78,format=yuv420p")
    run(["ffmpeg","-v","error","-y","-loop","1","-i",str(image),"-t",f"{seconds:.3f}","-vf",vf,
      "-an","-r","30","-c:v","libx264","-preset","veryfast","-crf","22","-pix_fmt","yuv420p",str(path)])
    return path

def make_endcard(topic,logo_path):
    path=WORK/"endcard.jpg"; im=Image.new("RGB",(W,H),(10,18,30)); d=ImageDraw.Draw(im)
    # Vertical dark gradient with a steel-blue glow.
    for y in range(H):
        f=y/H; col=(int(13+9*f),int(22+12*f),int(36+18*f))
        d.line((0,y,W,y),fill=col)
    logo=Image.open(logo_path).convert("RGBA")
    logo.thumbnail((470,470),Image.Resampling.LANCZOS)
    # Black-key transparency: soften near-black background to remove the rectangular tile.
    pix=logo.load()
    for yy in range(logo.height):
        for xx in range(logo.width):
            r,g,b,a=pix[xx,yy]
            lum=(r+g+b)/3
            alpha=max(0,min(255,int((lum-12)*4.0)))
            pix[xx,yy]=(r,g,b,alpha)
    im.paste(logo,(W//2-logo.width//2,500),logo)
    d=ImageDraw.Draw(im)
    font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",52)
    sub=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",32)
    d.text((W//2,1130),"MINUTE MYSTÈRE",font=font,fill=(218,226,235),anchor="mm")
    d.text((W//2,1245),"1 minute pour découvrir l’incroyable",font=sub,fill=(155,174,194),anchor="mm")
    d.text((W//2,1550),topic[:80],font=sub,fill=(185,198,211),anchor="mm")
    im.save(path,quality=94); return path

def main():
    if not LOGO.exists(): raise SystemExit("Logo manquant : minute-mystere-logo.jpg")
    sentences=get_sentences()
    if len(sentences)<4: raise SystemExit("Script trop court ou mal ponctué.")
    meta=read_meta(); topic=str(meta.get("topic","Minute Mystère"))
    # Une seule requête TTS pour toute la narration : limite les appels et les risques
    # de throttling. Les sous-titres sont calés par proportion du nombre de mots.
    narration=WORK/"narration.wav"
    full_narration=" ".join(sentences)
    tts(full_narration,narration)
    voice_duration=duration(narration)
    sentence_weights=[max(1,len(re.findall(r"\b[\wÀ-ÿ’'-]+\b",s,re.UNICODE))) for s in sentences]
    total_words=sum(sentence_weights)
    voice_durations=[voice_duration*w/total_words for w in sentence_weights]
    srt=make_srt(sentences,voice_durations)
    images,queries=get_images(topic,sentences)
    if not images: images=[fallback_card(topic,0)]
    # Group narration beats into roughly 4-6 second visual scenes.
    scene_items=[]; cur=[]; secs=0
    for sentence_index,(sentence,sec) in enumerate(zip(sentences,voice_durations)):
        cur.append(sentence); secs+=sec
        if secs>=4.5:
            scene_items.append(( " ".join(cur),secs)); cur=[]; secs=0
    if cur: scene_items.append((" ".join(cur),secs))
    clips=[]; scene_secs=[]
    for i,(text,sec) in enumerate(scene_items):
        # Réutiliser les visuels récupérés plutôt que d'insérer des cartes
        # textuelles à chaque scène supplémentaire. Le mouvement/cadrage varie.
        img=images[i%len(images)]
        clips.append(scene_clip(img,sec,i)); scene_secs.append(sec)
    # Concatenate scenes with no re-encoding; all clips share the same codec/format.
    scene_list=WORK/"scenes.txt"
    scene_list.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips),encoding="utf-8")
    base=WORK/"base.mp4"
    run(["ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(scene_list),"-c","copy",str(base)])
    endcard=make_endcard(topic,LOGO)
    endclip=WORK/"endcard.mp4"
    run(["ffmpeg","-v","error","-y","-loop","1","-i",str(endcard),"-t","2.5","-vf","scale=1080:1920,format=yuv420p",
        "-r","30","-an","-c:v","libx264","-preset","veryfast","-crf","22",str(endclip)])
    finalbase=WORK/"base_with_end.mp4"
    run(["ffmpeg","-v","error","-y","-i",str(base),"-i",str(endclip),"-filter_complex",
        "[0:v][1:v]concat=n=2:v=1:a=0,format=yuv420p[v]","-map","[v]","-c:v","libx264","-preset","veryfast","-crf","21",str(finalbase)])
    total=duration(finalbase)
    # Watermark with transparent background and no corner logo.
    logo=Image.open(LOGO).convert("RGBA")
    side=min(logo.size); logo=logo.crop(((logo.width-side)//2,(logo.height-side)//2,(logo.width+side)//2,(logo.height+side)//2))
    logo.thumbnail((290,290),Image.Resampling.LANCZOS)
    px=logo.load()
    for y in range(logo.height):
        for x in range(logo.width):
            r,g,b,a=px[x,y]; lum=(r+g+b)/3
            px[x,y]=(r,g,b,int(max(0,min(255,(lum-10)*3.2))*0.16))
    wm=WORK/"watermark.png"; logo.save(wm)
    ambience=WORK/"ambience.wav"
    run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f"anoisesrc=color=pink:amplitude=0.006:sample_rate=44100:duration={total:.2f}",
        "-af",f"lowpass=f=850,volume=0.22,afade=t=in:st=0:d=1,afade=t=out:st={max(0,total-1.5):.2f}:d=1.5",str(ambience)])
    subtitle_path=str(srt).replace("\\","/").replace(":","\\:")
    style=("FontName=DejaVu Sans,FontSize=30,Bold=1,PrimaryColour=&H00FFFFFF,"
           "OutlineColour=&H00101828,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,"
           "MarginL=90,MarginR=90,MarginV=330")
    # Apply subtitles and watermark only to the narrated portion; end card is clean.
    graph=(f"[0:v]subtitles='{subtitle_path}':force_style='{style}'[cap];"
           f"[cap][3:v]overlay=x=(W-w)/2:y=H*0.42:enable='lt(t,{voice_duration:.2f})'[v];"
           "[2:a]volume=0.16[amb];[1:a][amb]amix=inputs=2:duration=longest:dropout_transition=2,"
           "loudnorm=I=-16:LRA=11:TP=-1.5[a]")
    run(["ffmpeg","-v","error","-y","-i",str(finalbase),"-i",str(narration),"-i",str(ambience),"-loop","1","-i",str(wm),
        "-filter_complex",graph,"-map","[v]","-map","[a]","-t",f"{total:.2f}","-c:v","libx264","-preset","veryfast",
        "-crf","21","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart",str(OUTPUT)])
    plan={"voice":VOICE,"format":"1080x1920","fps":FPS,"topic":topic,
      "scenes":[{"scene":i+1,"duration":round(s,2),"search_query":queries[min(i,len(queries)-1)] if queries else topic} for i,s in enumerate(scene_secs)]}
    (ROOT/"scene_plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    if not OUTPUT.exists() or OUTPUT.stat().st_size<250_000: raise SystemExit("QC: MP4 absent ou anormalement petit.")
    final_duration=duration(OUTPUT)
    if not 20 <= final_duration <= 100: raise SystemExit(f"QC: durée inhabituelle ({final_duration:.1f}s).")
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(OUTPUT)],text=True))
    video=next((x for x in probe.get("streams",[]) if x.get("codec_type")=="video"),None)
    audio=next((x for x in probe.get("streams",[]) if x.get("codec_type")=="audio"),None)
    if not video or (video.get("width"),video.get("height"))!=(1080,1920): raise SystemExit("QC: résolution vidéo incorrecte.")
    if not audio: raise SystemExit("QC: piste audio manquante.")
    if not (ROOT/"credits.txt").exists() or not (ROOT/"script_sources.txt").exists(): raise SystemExit("QC: crédits ou sources manquants.")
    print(f"QC OK : MP4 {OUTPUT.stat().st_size//1024} Ko | 1080x1920 | audio présent | durée={final_duration:.1f}s | voix={VOICE}")

if __name__=="__main__": main()
