#!/usr/bin/env python3
import json
from pathlib import Path
from PIL import Image
B=Path(__file__).resolve().parents[1]; b=json.loads((B/"board.json").read_text(encoding="utf-8")); s=b["scenes"]
assert s and [x["scene_id"] for x in s]==[f"S{i:03d}" for i in range(1,len(s)+1)]
assert all(x.get("motion") in {"zoom_in","zoom_out","pan_right","pan_left","pan_up","pan_down","static"} for x in s)
assert all(x.get("image_count")==1 for x in s)
assert not any(s[i]["motion"]==s[i-1]["motion"]==s[i-2]["motion"] for i in range(2,len(s)))
for x in s:
 p=B/"assets/final"/(x["scene_id"]+".jpg"); assert p.is_file() and p.stat().st_size>0
 with Image.open(p) as im: assert im.format=="JPEG" and abs(im.width/im.height-16/9)<0.01
assert (B/"assets/end_card.png").is_file() and (B/"assets/chapter_card_bg.png").is_file()
assert (B/"launch/render_approved.txt").read_text(encoding="utf-8").strip() in {"approved","render: approved"}
for name in ["board.json","storyboard.csv","source_script.txt","format_v2_spec.md","chapter_cards.txt","credits_generated.txt","scene_id_map.md"]:
 assert (B/name).is_file() and (B/name).stat().st_size>0, name
with Image.open(B/"assets/chapter_card_bg.png") as im: assert im.format=="PNG" and im.size==(1672,941)
cards=[x for x in b.get("chapter_cards",[]) if x.get("id")]
card_lines=[x.strip() for x in (B/"chapter_cards.txt").read_text(encoding="utf-8-sig").splitlines() if x.strip()]
assert len(cards)==len(card_lines), f"chapter card count mismatch: board.json={len(cards)}, chapter_cards.txt={len(card_lines)}"
assert len(cards)==10, f"V168 requires 10 chapter cards (C00-C09), got {len(cards)}"
assert [x.get("id") for x in cards]==[f"C{i:02d}" for i in range(len(cards))], "board chapter_cards IDs must be C00-C09 in order"
assert [x.get("title") for x in cards]==card_lines, "board.json chapter_cards titles must match chapter_cards.txt"
chapter_ids={x["id"] for x in cards}
assert all(x.get("chapter_id") in chapter_ids for x in s), "scene references unknown chapter_id"
assert [x["chapter_id"] for x in s]==sorted([x["chapter_id"] for x in s], key=lambda cid:int(cid[1:])), "scene chapters must be in chapter order"
assert len({x["chapter_id"] for x in s})==len(cards), "every chapter card must have at least one scene"
print(json.dumps({"passed":True,"scenes":len(s),"blur":[],"chapters":len(cards)}))
