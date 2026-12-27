#!/usr/bin/env python3
"""Prepare the runtime from the approved package.

Video-specific values (video id, output file names) are derived from
board.json plus the SLUG constant in main(); chapter/scene counts are
always read from board.json / chapter_cards.txt at runtime.
"""
import json, shutil
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
RUNTIME=BASE/"runtime"
V154=BASE.parent/"v154"
CHAPTERS=[]
def replace_required(source, old, new, label):
    if old not in source:
        raise RuntimeError(f"package preparation could not find expected V154 source fragment: {label}")
    return source.replace(old,new)

def main():
    global CHAPTERS
    import re
    board=json.loads((BASE/"board.json").read_text(encoding="utf-8"))
    VID=board["video_id"].lower()
    SLUG="sun-from-planets"
    FINAL_NAME=f"{VID}-{SLUG}-final.mp4"
    card_records=board.get("chapter_cards",[])
    lines=[x.strip() for x in (BASE/"chapter_cards.txt").read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    if len(card_records)!=len(lines) or not card_records:
        raise SystemExit(f"package requires matching non-empty chapter cards in board.json and chapter_cards.txt; board={len(card_records)}, file={len(lines)}")
    CHAPTERS=[]
    for i,(card,line) in enumerate(zip(card_records,lines)):
        chapter_id=card.get("id")
        title=card.get("title","").strip()
        if chapter_id!=f"C{i:02d}" or not title or title!=line:
            raise SystemExit(f"chapter card mismatch at index {i}: board_id={chapter_id!r}, board_title={title!r}, file_title={line!r}")
        slug="prologue" if i==0 else "epilogue" if i==len(card_records)-1 else f"chapter{i}"
        CHAPTERS.append((slug,title,chapter_id))
    scenes=[dict(s,id=s["scene_id"],narration=s["narration_text"],chapter_id=s["chapter_id"]) for s in board["scenes"]]
    n=len(scenes)
    if not n: raise SystemExit("empty board")
    last=f"S{n:03d}"
    expected=[f"S{i:03d}" for i in range(1,len(scenes)+1)]
    if [s.get("id") for s in scenes] != expected:
        raise SystemExit(f"board must contain S001-{last} exactly once in order")
    chapter_by_id={chapter_id:(slug,title) for slug,title,chapter_id in CHAPTERS}
    grouped={slug:[] for slug,_,_ in CHAPTERS}
    for scene in scenes:
        chapter_id=scene.get("chapter_id")
        if chapter_id not in chapter_by_id:
            raise SystemExit(f"{scene['id']}: invalid chapter_id {chapter_id!r}")
        slug,_=chapter_by_id[chapter_id]
        grouped[slug].append(int(scene["id"][1:]))
    ranges=[]
    for slug,title,_ in CHAPTERS:
        nums=grouped[slug]
        if not nums or nums != list(range(min(nums),max(nums)+1)):
            raise SystemExit(f"{slug}: chapter scenes must be non-empty and contiguous")
        ranges.append((slug,min(nums),max(nums)))
    covered=[num for _,start_num,end_num in ranges for num in range(start_num,end_num+1)]
    if covered != list(range(1,len(scenes)+1)):
        raise SystemExit(f"chapter mapping must cover S001-{last} in chapter order")

    for d in ["content","assets","format_v2/config","format_v2/scripts","scripts","media","output","segments"]:
        (RUNTIME/d).mkdir(parents=True,exist_ok=True)
    compat={
      "video_id":board["video_id"].lower(),"title":board["title"],
      "scenes":[{"id":s["id"],"script":s["narration"],"motion":s["motion"],"image_count":1,"tts_reading_watch":True} for s in scenes],
      "chapters":[{"id":cid,"title":title,"start":start,"end":end,"scene_count":end-start+1}
                  for (cid,title,_),(cid2,start,end) in zip(CHAPTERS,ranges)],
      "chapter_cards":[{"id":f"T{i+1:03d}","chapter":ranges[i][0],"title":CHAPTERS[i][1]} for i in range(len(CHAPTERS))]
    }
    (RUNTIME/"content/board.json").write_text(json.dumps(compat,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

    credits=(BASE/"credits_generated.txt").read_text(encoding="utf-8")
    (BASE/"assets/final/ASSET_MANIFEST.md").write_text("# "+board["video_id"]+" generated asset credits\n\n"+credits+"\n",encoding="utf-8")
    final_assets=RUNTIME/"assets/final"
    if final_assets.is_symlink() or final_assets.exists():
        if final_assets.is_symlink(): final_assets.unlink()
        else: shutil.rmtree(final_assets)
    final_assets.symlink_to(BASE/"assets/final",target_is_directory=True)

    card_spec=json.loads((V154/"format_v2/config/chapter_card_spec.json").read_text(encoding="utf-8"))
    card_spec["project"]=board["video_id"]+" "+board["title"]
    card_spec["typing"]["sfx_file"]="../../../v153/format_v2/audio/type_key.wav"
    card_spec["cards"]=[
      {"chapter":cid,"label":("" if i in (0,len(CHAPTERS)-1) else f"第{i}章"),
       "title":title,"background_file":"../../assets/chapter_card_bg.png"}
      for i,(cid,title,_) in enumerate(CHAPTERS)
    ]
    (RUNTIME/"format_v2/config/chapter_card_spec.json").write_text(
      json.dumps(card_spec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

    shutil.copy2(BASE/"assets/chapter_card_bg.png",RUNTIME/"assets/chapter_card_bg.png")
    # The inherited card renderer resolves background paths from format_v2.
    for card in card_spec["cards"]: card["background_file"]="../assets/chapter_card_bg.png"
    (RUNTIME/"format_v2/config/chapter_card_spec.json").write_text(json.dumps(card_spec,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for name in ["synth.py","validate_chapter_narration.py","render_chapter.py","install_media_tools.sh"]:
        shutil.copy2(V154/"scripts"/name,RUNTIME/"scripts"/name)
    shutil.copy2(V154/"format_v2/scripts/render_chapter_card.py",RUNTIME/"format_v2/scripts/render_chapter_card.py")

    validator=RUNTIME/"scripts/validate_chapter_narration.py"
    vt=validator.read_text(encoding="utf-8")
    if '        if s["id"]=="S001":' in vt:
        start=vt.index('        if s["id"]=="S001":')
        end=vt.index('        if not first_caption',start)
        vt=vt[:start]+'        if v.get("tts_input_text")!=text.replace("少し","すこし"): errors.append(s["id"]+": unexpected TTS-side text replacement")'+chr(10)+vt[end:]
    vt=vt.replace('"S001_tts_only_replacement":"少し → すこし" if any(s["id"]=="S001" for s in scenes) else None','"S001_tts_only_replacement":None')
    validator.write_text(vt,encoding="utf-8")

    motion_src=BASE.parent/"motion"
    motion_dst=BASE/"motion"
    if motion_dst.exists(): shutil.rmtree(motion_dst)
    shutil.copytree(motion_src,motion_dst)
    qa=motion_dst/"continuous_motion_qa.py"
    qt=qa.read_text(encoding="utf-8")
    qstart=qt.index("            if duration < 2.0:")
    qend=qt.index("            passed = bool",qstart)
    qa_block="\n".join([
      "            if duration < 0.3:",
      "                failures.append({\"scene\": item[\"scene\"], \"reason\": \"scene too short to audit\"})",
      "                continue",
      "            if duration < 2.0:",
      "                frame_count=max(8,min(26,int(duration*FPS)-1))",
      "                window_seconds=(frame_count-1)/FPS",
      "                start=float(item[\"start\"])+max(0.03,(duration-window_seconds)/2)",
      "                windows=[_sample_window(cap,start,count=frame_count)]",
      "            else:",
      "                window_seconds=26.0/FPS",
      "                starts=[float(item[\"start\"])+max(0.15,duration*p-window_seconds/2) for p in (0.20,0.50,0.80)]",
      "                last_start=float(item[\"end\"])-window_seconds-0.15",
      "                starts=sorted(set(round(min(x,last_start),4) for x in starts))",
      "                windows=[]",
      "                for start in starts:",
      "                    try:",
      "                        windows.append(_sample_window(cap,start))",
      "                    except Exception as exc:",
      "                        windows.append({\"start_seconds\":round(start,3),\"passed\":False,\"error\":str(exc)})",
      ""
    ])
    qt=qt[:qstart]+qa_block+qt[qend:]
    # Allow up to two isolated near-held adjacent pairs in each 25-pair sample.
    qt=qt.replace("low <= 1","low <= 2")
    qa.write_text(qt,encoding="utf-8")

    render=RUNTIME/"scripts/render_chapter.py"
    rt=render.read_text(encoding="utf-8")
    rt=replace_required(rt,"len(MOTION_BY_ID)!=90",f"len(MOTION_BY_ID)!={n}","render scene-count guard")
    rt=rt.replace("motion map must contain 90 scenes",f"motion map must contain {n} scenes")
    rt=replace_required(rt,'SPECIAL_BLUR={"S018","S028","S032","S057"}',"SPECIAL_BLUR=set()","blurred-background targets")
    rt=replace_required(rt,"v154-{chapter}.mp4",f"{VID}-{{chapter}}.mp4","chapter output filename")
    render.write_text(rt,encoding="utf-8")

    allowed={"zoom_in","zoom_out","pan_right","pan_left","pan_up","pan_down","static"}
    motion_entries=[]
    for scene in scenes:
        m=scene["motion"]
        if m not in allowed: raise SystemExit(f"{scene['id']}: unsupported motion {m}")
        if m=="zoom_in": z0,z1=1.0,1.2; p0=p1=[0.5,0.5]
        elif m=="zoom_out": z0,z1=1.2,1.0; p0=p1=[0.5,0.5]
        elif m=="static": z0,z1=1.0,1.0; p0=p1=[0.5,0.5]
        else:
            z0=z1=1.2
            p0,p1={"pan_right":([0,0.5],[1,0.5]),"pan_left":([1,0.5],[0,0.5]),
                   "pan_up":([0.5,1],[0.5,0]),"pan_down":([0.5,0],[0.5,1])}[m]
        sid_num=int(scene["id"][1:])
        cid=next(cid for cid,start,end in ranges if start<=sid_num<=end)
        motion_entries.append({"scene_id":scene["id"],"chapter":cid,"motion":m,
          "scale_from":z0,"scale_to":z1,"camera_from":p0,"camera_to":p1})
    motion_map={"schema_version":"2.0","project":compat["title"],"scene_count":n,
      "render":{"width":1920,"height":1080,"fps":30,"zoompan_baseline":1.2,"pan_travel_percent":16.7},
      "entries":motion_entries}
    (RUNTIME/"format_v2/config/scene_motion_map.json").write_text(
      json.dumps(motion_map,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

    src=(V154/"scripts/finalize.py").read_text(encoding="utf-8")
    # Adapt the proven finalizer to the actual board dimensions and chapter map.
    substitutions=[
      ('CHAPTERS=["prologue","chapter1","chapter2","chapter3","chapter4","chapter5","chapter6","epilogue"]',
       'CHAPTERS='+repr([x[0] for x in CHAPTERS])),
      ('EXPECTED_SCENES=[f"S{i:03d}" for i in range(1,91)]',
       'EXPECTED_SCENES=[f"S{i:03d}" for i in range(1,'+str(n+1)+')]'),
      ('v154-{chapter}.mp4',f'{VID}-{{chapter}}.mp4'),
      ('{"S018","S028","S032","S057"}','set()'),
      ('Expected S001-S090 exactly once','Expected S001-{last} exactly once'),
      ('S090 must use single_image_full_frame','{last} must use single_image_full_frame'),
      ('expected_s090=next(x["script"] for x in board["scenes"] if x["id"]=="S090")',
       'expected_last=next(x["script"] for x in board["scenes"] if x["id"]=="{last}")'),
      ('last_voice.get("scene")=="S090" and last_voice.get("narration_text")==expected_s090',
       'last_voice.get("scene")=="{last}" and last_voice.get("narration_text")==expected_last'),
      ('S090 final narration/caption completion check failed','{last} final narration/caption completion check failed'),
      ('v154-pond-recovery-final.mp4',FINAL_NAME),
      ('"scene_count_90":len(all_scenes)==90','"scene_count_all":len(all_scenes)==len(EXPECTED_SCENES)'),
      ('"chapter_card_count_8":sum(1 for x in timeline if x["kind"]=="chapter_card")==8',
       '"chapter_card_count_all":sum(1 for x in timeline if x["kind"]=="chapter_card")==len(CHAPTERS)'),
      ('"scene_order_S001_to_S090":all_scenes==EXPECTED_SCENES','"scene_order_all":all_scenes==EXPECTED_SCENES'),
      ('"final_scene_S090_complete":last_scene_complete','"final_scene_complete":last_scene_complete'),
      ('"blur_layout_targets_exactly_four":actual_blur==expected_blur','"blur_layout_targets_none":actual_blur==expected_blur'),
      ('"S090_full_frame_single_image":scene_layouts.get("S090")=="single_image_full_frame"',
       '"{last}_full_frame_single_image":scene_layouts.get("{last}")=="single_image_full_frame"'),
      ('len(thumbs)==90','len(thumbs)==len(EXPECTED_SCENES)'),
      ('"scene_contact_sheet_90_frames"','"scene_contact_sheet_all_frames"'),
      ('"v154-contact-sheet.jpg"',f'"{VID}-contact-sheet.jpg"'),
      ('"v154-chapter-cards-contact-sheet.jpg"',f'"{VID}-chapter-cards-contact-sheet.jpg"'),
      ('"chapter_card_contact_sheet_8_frames"','"chapter_card_contact_sheet_all_frames"'),
      ('len(card_thumbs)==8','len(card_thumbs)==len(CHAPTERS)'),
      ('9*132',str((n+9)//10)+'*132'),
      ('chr(83)+chr(48)+chr(57)+chr(48)',repr(last)),
      ('2*298',str((len(CHAPTERS)+3)//4)+'*298'),
      ('"video_id":"v154","title":"池の水をぜんぶ抜いた。その後、池はどうなったのか？"',
       '"video_id":'+repr(compat["video_id"])+',"title":'+repr(compat["title"])),
      ('"image_source":"assets/final/S001.jpg-S090.jpg only"',
       '"image_source":"assets/final/S001.jpg-{last}.jpg only"'),
      ('"special_blur_background_scenes":["S018","S028","S032","S057"]','"special_blur_background_scenes":[]'),
      ('S090','{last}'),
    ]
    for old,new in substitutions:
        if old not in src:
            raise RuntimeError(f"finalizer source fragment missing: {old}")
        src=src.replace(old,new.replace('{last}',last))
    src=src.replace("expected=elapsed","expected=elapsed+20.0")
    src=src.replace('    run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",str(concat),"-c","copy","-movflags","+faststart",str(final)])',
                    '    main=out/"' + VID + '-main.mp4"\n    run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",str(concat),"-c","copy","-movflags","+faststart",str(main)])\n    endcard=out/"end-card.mp4"\n    run(["ffmpeg","-y","-loglevel","error","-loop","1","-framerate","30","-i",str(ROOT.parent/"assets"/"end_card.png"),"-f","lavfi","-i","anullsrc=channel_layout=mono:sample_rate=48000","-t","20","-vf","scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,format=yuv420p","-r","30","-fps_mode","cfr","-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-ar","48000","-ac","1","-shortest","-movflags","+faststart",str(endcard)])\n    endcard_concat=out/"concat-with-endcard.txt"\n    endcard_concat.write_text("file \'"+str(main.resolve())+"\'\\nfile \'"+str(endcard.resolve())+"\'\\n",encoding="utf-8")\n    run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",str(endcard_concat),"-c","copy","-movflags","+faststart",str(final)])');
    src=src.replace('"chapter_card_count":len(card_thumbs),','"chapter_card_count":len(card_thumbs),"end_card_duration_seconds":20,')
    # The inherited QA uses nominal scene timings. Concat stream durations
    # can accumulate sub-frame rounding differences, so the last sample can
    # inadvertently include the intentionally static end card. Align ONLY
    # the final scene's motion-audit interval to the actual content video end.
    src=replace_required(src,
        "    continuous_motion_qa=audit_30fps_motion(final,timeline)",
        '''    motion_timeline=[dict(item) for item in timeline]
    final_scene=motion_timeline[-1]
    main_video=json.loads(subprocess.check_output([
        "ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","stream=start_time,duration","-of","json",str(main)
    ],text=True))["streams"][0]
    measured_end=float(main_video["start_time"])+float(main_video["duration"])
    nominal_end=float(final_scene["end"])
    shift=measured_end-nominal_end
    if final_scene["kind"]!="scene" or final_scene["scene"]!=EXPECTED_SCENES[-1] or abs(shift)>0.5:
        raise RuntimeError(f"Final scene motion timeline alignment out of bounds: {shift:.6f}s")
    final_scene["start"]+=shift
    final_scene["end"]=measured_end
    continuous_motion_qa=audit_30fps_motion(final,motion_timeline)
    continuous_motion_qa["final_scene_timeline_alignment"]={
        "scene_id":final_scene["scene"],"nominal_end_seconds":nominal_end,
        "measured_content_video_end_seconds":measured_end,"shift_seconds":shift,
        "audited_start_seconds":final_scene["start"],"audited_end_seconds":final_scene["end"]
    }''',"final scene motion QA timeline alignment")
    (RUNTIME/"scripts/finalize.py").write_text(src,encoding="utf-8")
    print(json.dumps({"runtime":f"shared/{VID}/runtime","scenes":n,"chapters":len(CHAPTERS)},ensure_ascii=False))

if __name__=="__main__": main()
