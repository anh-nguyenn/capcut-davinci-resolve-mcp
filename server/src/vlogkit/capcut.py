"""Write the compiled edit as a CapCut project.

usage: python -m vlogkit.capcut status               is CapCut installed, where are its projects
       python -m vlogkit.capcut list                 the projects CapCut has (name, length, last change)
       python -m vlogkit.capcut build [name]         write the edit as a new CapCut project
       python -m vlogkit.capcut inspect <name>       tracks and clips of an existing project (read only)

CapCut has no scripting interface, so nothing here talks to the running app. A CapCut project
("draft") is a folder of JSON files in ~/Movies/CapCut/User Data/Projects/com.lveditor.draft; this
module writes a new folder there and CapCut lists it the next time its home screen loads. Exporting
the video is done in CapCut (Export button): there is no way to start it from outside.

It only ever adds a new project folder. It never edits or deletes an existing project and never
touches CapCut's own index file.

How the edit maps: pictures go on the main track with their own sound muted (the sound is in the
stems, as with Resolve); layers and every caption or overlay go on overlay tracks; fades, push-ins,
dissolves and dips are keyframes; freezes are stills; reversed shots are small pre-reversed files;
colour looks are attached as .cube LUT files, which CapCut reads straight from their path.
Times in a draft are microseconds.
"""
import os, sys, json, uuid, time, subprocess
try:
    from . import lib as L
except SystemExit:
    L = None          # status, list and inspect need no footage folder

DRAFTS = os.environ.get("VLOGKIT_CAPCUT_DRAFTS") or os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft")
APPS = ["/Applications/CapCut.app", os.path.expanduser("~/Applications/CapCut.app")]
US = 1_000_000
PHOTO_DUR = 10_800_000_000
FORMAT = {"version": 360000, "new_version": "177.0.0", "app_version": "9.0.0"}      # the draft format this writes


def uid():
    return str(uuid.uuid4()).upper()


def app_version():
    for a in APPS:
        p = os.path.join(a, "Contents", "Info.plist")
        if os.path.exists(p):
            r = subprocess.run(["/usr/libexec/PlistBuddy", "-c", "Print :CFBundleShortVersionString", p], capture_output=True, text=True)
            return r.stdout.strip() or "unknown"
    return None


def kf(prop, points):
    """keyframes for one property; points = [(microseconds from the start of the clip, value), ...]"""
    return {"id": uid(), "material_id": "", "property_type": prop,
            "keyframe_list": [{"id": uid(), "curveType": "Line", "graphID": "", "left_control": {"x": 0.0, "y": 0.0}, "right_control": {"x": 0.0, "y": 0.0},
                               "string_value": "", "time_offset": int(t), "values": [float(v)]} for t, v in points]}


class Draft:
    """A CapCut project being assembled. Tracks stack in the order they are created (later = on top)."""

    def __init__(self, name, w, h, fps):
        self.name = name; self.w = w; self.h = h; self.fps = fps; self.tracks = []; self.media = []; self._mat = {}
        self.m = {k: [] for k in ("audio_balances", "audio_effects", "audio_fades", "audio_track_indexes", "audios", "beats", "canvases", "chromas", "color_curves",
                                  "digital_humans", "drafts", "effects", "flowers", "green_screens", "handwrites", "hsl", "images", "log_color_wheels", "loudnesses",
                                  "manual_deformations", "masks", "material_animations", "material_colors", "placeholder_infos", "placeholders", "plugin_effects",
                                  "primary_color_wheels", "realtime_denoises", "shapes", "smart_crops", "smart_relights", "sound_channel_mappings", "speeds", "stickers",
                                  "tail_leaders", "text_templates", "texts", "transitions", "video_effects", "video_trackings", "videos", "vocal_beautifys", "vocal_separations")}

    # ---- materials
    def video(self, path, kind="video", dur=PHOTO_DUR, w=None, h=None, audio=False, crop=None):
        """a video or photo file (crop = (x0, y0, x1, y1) as fractions of the picture); returns the material id"""
        key = (path, kind, crop)
        if key in self._mat:
            return self._mat[key]
        c = crop or (0.0, 0.0, 1.0, 1.0); i = uid(); self._mat[key] = i
        self.m["videos"].append({
            "id": i, "type": kind, "duration": int(dur), "path": path, "media_path": "", "material_name": os.path.basename(path), "has_audio": bool(audio),
            "width": int(w or self.w), "height": int(h or self.h), "category_id": "", "category_name": "local", "check_flag": 62978047,
            "crop": {"upper_left_x": c[0], "upper_left_y": c[1], "upper_right_x": c[2], "upper_right_y": c[1], "lower_left_x": c[0], "lower_left_y": c[3], "lower_right_x": c[2], "lower_right_y": c[3]},
            "crop_ratio": "free", "crop_scale": 1.0, "extra_type_option": 0, "source": 0, "source_platform": 0, "audio_fade": None, "cartoon_path": "", "formula_id": "",
            "freeze": None, "has_sound_separated": False, "intensifies_audio_path": "", "intensifies_path": "", "is_ai_generate_content": False, "is_copyright": False,
            "is_text_edit_overdub": False, "is_unified_beauty_mode": False, "local_id": "", "local_material_id": "", "material_id": "", "material_url": "",
            "matting": {"flag": 0, "has_use_quick_brush": False, "has_use_quick_eraser": False, "interactiveTime": [], "path": "", "strokes": []},
            "multi_camera_info": None, "object_locked": None, "origin_material_id": "", "picture_from": "none", "picture_set_category_id": "", "picture_set_category_name": "",
            "request_id": "", "reverse_intensifies_path": "", "reverse_path": "", "smart_motion": None,
            "stable": {"matrix_path": "", "stable_level": 0, "time_range": {"duration": 0, "start": 0}}, "team_id": "", "aigc_type": "none", "unique_id": "",
            "video_algorithm": {"algorithms": [], "deflicker": None, "motion_blur_config": None, "noise_reduction": None, "path": "", "quality_enhance": None, "time_range": None}})
        if not any(x["file_Path"] == path for x in self.media):
            self.media.append({"create_time": int(time.time()), "duration": int(dur if kind == "video" else 5 * US), "extra_info": os.path.basename(path), "file_Path": path,
                               "height": int(h or self.h), "id": str(uuid.uuid4()), "import_time": int(time.time()), "import_time_ms": int(time.time() * 1e6), "item_source": 1, "md5": "",
                               "metetype": kind, "roughcut_time_range": {"duration": int(dur if kind == "video" else -1), "start": 0 if kind == "video" else -1},
                               "sub_time_range": {"duration": -1, "start": -1}, "type": 0, "width": int(w or self.w)})
        return i

    def audio(self, path, dur):
        key = (path, "audio", None)
        if key in self._mat:
            return self._mat[key]
        i = uid(); self._mat[key] = i
        self.m["audios"].append({
            "id": i, "unique_id": "", "type": "extract_music", "name": os.path.basename(path), "duration": int(dur), "path": path, "category_name": "local", "wave_points": [],
            "music_id": "", "app_id": 0, "text_id": "", "tone_type": "", "source_platform": 0, "video_id": "", "effect_id": "", "resource_id": "", "third_resource_id": "",
            "category_id": "", "intensifies_path": "", "formula_id": "", "check_flag": 1, "team_id": "", "local_material_id": "", "tone_speaker": "", "tone_effect_id": "",
            "tone_effect_name": "", "tone_platform": "", "tone_category_id": "", "tone_category_name": "", "tone_second_category_id": "", "tone_second_category_name": "",
            "request_id": "", "query": "", "search_id": "", "is_text_edit_overdub": False, "is_ugc": False, "is_ai_clone_tone": False, "source_from": "", "copyright_limit_type": "none"})
        self.media.append({"create_time": int(time.time()), "duration": int(dur), "extra_info": os.path.basename(path), "file_Path": path, "height": 0, "id": str(uuid.uuid4()),
                           "import_time": int(time.time()), "import_time_ms": int(time.time() * 1e6), "item_source": 1, "md5": "", "metetype": "music",
                           "roughcut_time_range": {"duration": int(dur), "start": 0}, "sub_time_range": {"duration": -1, "start": -1}, "type": 0, "width": 0})
        return i

    def _extra(self, kind, speed):
        def add(lst, item):
            self.m[lst].append(item); return item["id"]
        refs = [add("speeds", {"id": uid(), "type": "speed", "mode": 0, "speed": float(speed), "curve_speed": None}),
                add("placeholder_infos", {"id": uid(), "type": "placeholder_info", "meta_type": "none", "res_path": "", "res_text": "", "error_path": "", "error_text": ""})]
        if kind == "video":
            refs += [add("canvases", {"id": uid(), "type": "canvas_color", "color": "", "blur": 0.0, "image": "", "album_image": "", "image_id": "", "image_name": "", "source_platform": 0, "team_id": ""}),
                     add("material_animations", {"id": uid(), "type": "sticker_animation", "animations": [], "multi_language_current": "none"})]
        else:
            refs += [add("beats", {"id": uid(), "type": "beats", "enable_ai_beats": False, "gear": 404, "gear_count": 0, "mode": 404, "user_beats": [], "user_delete_ai_beats": None,
                                   "ai_beats": {"melody_url": "", "melody_path": "", "beats_url": "", "beats_path": "", "melody_percents": [0.0], "beat_speed_infos": []}})]
        refs += [add("sound_channel_mappings", {"id": uid(), "type": "", "audio_channel_mapping": 0, "is_config_open": False})]
        if kind == "video":
            refs += [add("material_colors", {"id": uid(), "is_color_clip": False, "is_gradient": False, "solid_color": "", "gradient_colors": [], "gradient_percents": [],
                                             "gradient_angle": 90.0, "width": 0.0, "height": 0.0})]
        refs += [add("vocal_separations", {"id": uid(), "type": "vocal_separation", "choice": 0, "removed_sounds": [], "time_range": None, "production_path": "",
                                           "final_algorithm": "", "enter_from": ""})]
        return refs

    # ---- tracks and clips
    def track(self, kind="video", name=""):
        t = {"id": uid(), "type": kind, "flag": 2 if (kind == "video" and any(x["type"] == "video" for x in self.tracks)) else 0, "attribute": 0,
             "name": name, "is_default_name": not name, "segments": []}
        self.tracks.append(t); return t

    def clip(self, track, material, start, dur, src=0, speed=1.0, volume=1.0, scale=1.0, x=0.0, y=0.0, rot=0.0, alpha=1.0, flip=False, keys=()):
        """Place a material on a track. start, dur, src are microseconds (timeline start, timeline length, source start);
        scale 1.0 = fitted into the frame; x, y = position of its centre in half-frames (0, 0 = centre; y up);
        rot = degrees clockwise; keys = keyframe sets made with kf(). Keyframe times count in SOURCE time: a point t
        after the clip starts is src + t * speed (for stills, just t)."""
        kind = "audio" if track["type"] == "audio" else "video"; idx = self.tracks.index(track)
        seg = {"id": uid(), "source_timerange": {"start": int(src), "duration": int(round(dur * abs(speed)))}, "target_timerange": {"start": int(start), "duration": int(dur)},
               "render_timerange": {"start": 0, "duration": 0}, "desc": "", "state": 0, "speed": float(speed), "is_loop": False, "is_tone_modify": False, "reverse": False,
               "intensifies_audio": False, "cartoon": False, "volume": float(volume), "last_nonzero_volume": 1.0,
               "clip": None if kind == "audio" else {"scale": {"x": float(scale), "y": float(scale)}, "rotation": float(rot), "transform": {"x": float(x), "y": float(y)},
                                                     "flip": {"vertical": False, "horizontal": bool(flip)}, "alpha": float(alpha)},
               "uniform_scale": None if kind == "audio" else {"on": True, "value": 1.0}, "material_id": material, "extra_material_refs": self._extra(kind, speed),
               "render_index": 0 if (kind == "audio" or track["flag"] == 0) else idx, "keyframe_refs": [], "enable_lut": kind == "video", "enable_adjust": kind == "video",
               "enable_hsl": False, "visible": True, "group_id": "", "enable_color_curves": True, "enable_hsl_curves": True, "track_render_index": idx,
               "hdr_settings": None if kind == "audio" else {"mode": 1, "intensity": 1.0, "nits": 1000}, "enable_color_wheels": True, "track_attribute": 0, "is_placeholder": False,
               "template_id": "", "enable_smart_color_adjust": False, "template_scene": "default", "common_keyframes": list(keys), "caption_info": None,
               "responsive_layout": {"enable": False, "target_follow": "", "size_layout": 0, "horizontal_pos_layout": 0, "vertical_pos_layout": 0},
               "enable_color_match_adjust": False, "enable_color_correct_adjust": False, "enable_adjust_mask": False, "raw_segment_id": "", "lyric_keyframes": None,
               "enable_video_mask": True, "digital_human_template_group_id": "", "color_correct_alg_result": "", "source": "segmentsourcenormal",
               "enable_mask_stroke": False, "enable_mask_shadow": False, "enable_color_adjust_pro": False, "segment_color_tag": ""}
        track["segments"].append(seg); return seg

    def lut(self, seg, cube, name):
        """grade a clip with a .cube file (CapCut reads it straight from the path)"""
        it = {"id": uid(), "type": "lut", "sub_type": "none", "value": 1.0, "visible": True, "platform": "all", "source_platform": 1, "name": name, "path": cube,
              "effect_id": "", "resource_id": "", "adjust_params": [], "apply_target_type": 0, "category_id": "", "category_name": "", "formula_id": "", "time_range": None, "version": ""}
        self.m["effects"].append(it); seg["extra_material_refs"].append(it["id"]); return it

    def text(self, track, text, start, dur, y=-0.78, size=7.0, color=(1.0, 1.0, 1.0)):
        """an editable caption (CapCut text, default font) centred at height y (-1 bottom .. 1 top)"""
        tid = uid()
        content = {"styles": [{"fill": {"alpha": 1.0, "content": {"render_type": "solid", "solid": {"alpha": 1.0, "color": list(color)}}}, "range": [0, len(text)], "size": size, "bold": True,
                               "italic": False, "underline": False, "strokes": [{"content": {"solid": {"alpha": 1.0, "color": [0.0, 0.0, 0.0]}}, "width": 0.08}]}], "text": text}
        self.m["texts"].append({"id": tid, "type": "subtitle", "content": json.dumps(content, ensure_ascii=False), "typesetting": 0, "alignment": 1, "letter_spacing": 0.0, "line_spacing": 0.02,
                                "line_feed": 1, "line_max_width": 0.82, "force_apply_line_max_width": False, "check_flag": 15, "global_alpha": 1.0, "add_type": 0, "has_shadow": False,
                                "background_alpha": 1.0, "background_color": "", "background_style": 0, "font_path": "", "font_size": size, "text_size": 30, "text_color": "#FFFFFF", "text_alpha": 1.0,
                                "words": {"end_time": [], "start_time": [], "text": []}, "fonts": [], "initial_scale": 1.0, "layer_weight": 1, "underline": False, "underline_offset": 0.22,
                                "underline_width": 0.05})
        seg = self.clip(track, tid, start, dur, y=y); seg["source_timerange"] = None; seg["render_index"] = 14000 + len(self.m["texts"])
        anim = {"id": uid(), "type": "sticker_animation", "animations": [], "multi_language_current": "none"}; self.m["material_animations"].append(anim)
        seg["extra_material_refs"] = [anim["id"]]; seg["enable_lut"] = seg["enable_adjust"] = False; seg["hdr_settings"] = None
        return seg

    # ---- writing
    def content(self):
        dur = max([s["target_timerange"]["start"] + s["target_timerange"]["duration"] for t in self.tracks for s in t["segments"]] or [0])
        plat = {"os": "mac", "os_version": "", "app_id": 359289, "app_version": FORMAT["app_version"], "app_source": "cc", "device_id": "", "hard_disk_id": "", "mac_address": ""}
        return {"canvas_config": {"ratio": "original", "width": self.w, "height": self.h, "background": None}, "color_space": 0,
                "config": {"adjust_max_index": 1, "attachment_info": [], "combination_max_index": 1, "export_range": None, "extract_audio_last_index": 1, "lyrics_recognition_id": "",
                           "lyrics_sync": True, "lyrics_taskinfo": [], "maintrack_adsorb": False, "material_save_mode": 0, "original_sound_last_index": 1, "record_audio_last_index": 1,
                           "sticker_max_index": 1, "subtitle_recognition_id": "", "subtitle_sync": True, "subtitle_taskinfo": [], "system_font_list": [], "video_mute": False,
                           "zoom_info_params": None},
                "cover": None, "create_time": 0, "duration": dur, "extra_info": None, "fps": float(self.fps), "free_render_index_mode_on": False, "group_container": None,
                "id": uid(), "is_drop_frame_timecode": False, "keyframe_graph_list": [],
                "keyframes": {"adjusts": [], "audios": [], "effects": [], "filters": [], "handwrites": [], "stickers": [], "texts": [], "videos": []},
                "last_modified_platform": plat, "platform": plat, "materials": self.m, "mutable_config": None, "name": "", "new_version": FORMAT["new_version"],
                "relationships": [], "render_index_track_mode_on": True, "retouch_cover": None, "source": "default", "static_cover_image_path": "", "time_marks": None,
                "tracks": self.tracks, "update_time": 0, "version": FORMAT["version"], "draft_type": "video", "mixed_track_mode_on": False, "path": "", "lyrics_effects": []}

    def write(self, cover=None):
        """create the project folder (never over an existing one); returns its path"""
        if not os.path.isdir(DRAFTS):
            raise SystemExit(f"CapCut's project folder was not found ({DRAFTS}). Open CapCut once so it creates it, or set VLOGKIT_CAPCUT_DRAFTS.")
        # one folder, directly in CapCut's project folder: a "/" in the title ("Day 1/2") would nest it where CapCut
        # does not look, and ".." would leave the project folder
        base = self.name.replace("/", " ").replace("\x00", "").strip(" .") or "vlog"; name = base; k = 1
        while os.path.exists(os.path.join(DRAFTS, name)):
            k += 1; name = f"{base} v{k}"
        d = os.path.join(DRAFTS, name); os.makedirs(d); c = self.content(); now = int(time.time() * 1e6)
        size = sum(os.path.getsize(x["file_Path"]) for x in self.media if os.path.exists(x["file_Path"]))
        meta = {"cloud_package_completed_time": "", "draft_cloud_capcut_purchase_info": "", "draft_cloud_last_action_download": False, "draft_cloud_materials": [],
                "draft_cloud_purchase_info": "", "draft_cloud_template_id": "", "draft_cloud_tutorial_info": "", "draft_cloud_videocut_purchase_info": "",
                "draft_cover": "draft_cover.jpg" if cover else "", "draft_deeplink_url": "",
                "draft_enterprise_info": {"draft_enterprise_extra": "", "draft_enterprise_id": "", "draft_enterprise_name": "", "enterprise_material": []},
                "draft_fold_path": d, "draft_id": uid(), "draft_is_ai_packaging_used": False, "draft_is_ai_shorts": False, "draft_is_article_video_draft": False,
                "draft_is_from_deeplink": "false", "draft_is_invisible": False, "draft_materials": [{"type": 0, "value": self.media}, {"type": 1, "value": []}],
                "draft_materials_copied_info": [], "draft_name": name, "draft_new_version": "", "draft_removable_storage_device": "", "draft_root_path": DRAFTS,
                "draft_segment_extra_info": [], "draft_timeline_materials_size_": size, "draft_type": "", "tm_draft_cloud_completed": "", "tm_draft_cloud_modified": 0,
                "tm_draft_create": now, "tm_draft_modified": now, "tm_draft_removed": 0, "tm_duration": c["duration"]}
        json.dump(c, open(os.path.join(d, "draft_info.json"), "w"), ensure_ascii=False, separators=(",", ":"))
        json.dump(meta, open(os.path.join(d, "draft_meta_info.json"), "w"), ensure_ascii=False, separators=(",", ":"))
        if cover and os.path.exists(cover):
            from PIL import Image
            Image.open(cover).convert("RGB").resize((960, int(960 * self.h / self.w))).save(os.path.join(d, "draft_cover.jpg"), quality=88)
        return d


# ================================================================ the edit list as a CapCut project
MOVIES = os.path.expanduser("~/Movies")
DIS, DIP, PUSH = 12, 8, 1.10          # dissolve length, dip half-length (frames); how far a push-in zooms


def media_root():
    return os.environ.get("VLOGKIT_CAPCUT_MEDIA") or os.path.join(MOVIES, "vlogkit")


class Media:
    """CapCut is sandboxed: besides files the user picks by hand it can only read the Movies folder. So every file
    the project uses is placed under ~/Movies/vlogkit/<video>/ as a copy-on-write clone (no extra disk space on the
    same APFS disk; a real copy on another disk)."""

    def __init__(self, slug):
        self.dir = os.path.join(media_root(), slug); os.makedirs(self.dir, exist_ok=True); self.n = 0; self.copied = 0

    def put(self, path, name=None):
        if os.path.realpath(path).startswith(os.path.realpath(MOVIES) + os.sep):
            return path
        dst = os.path.join(self.dir, name or os.path.basename(path)); st = os.stat(path)
        if os.path.exists(dst) and os.path.getsize(dst) == st.st_size and int(os.path.getmtime(dst)) == int(st.st_mtime):
            return dst
        if os.path.exists(dst):
            os.remove(dst)                                  # a stale clone of ours; the original is untouched
        if subprocess.run(["cp", "-cp", path, dst], capture_output=True).returncode != 0:
            import shutil
            shutil.copy2(path, dst)
        self.n += 1
        if os.stat(path).st_dev != os.stat(self.dir).st_dev:
            self.copied += st.st_size
        return dst


def _fit(w, h):
    f = min(L.W / w, L.H / h); return f, w * f, h * f


def _geom(e, w, h):
    """EDL transform (Resolve conventions) -> CapCut scale, x, y, rotation and crop box"""
    fit, fw, fh = _fit(w, h); z = float(e.get("zoom", 1.0)); crop = None; dx = dy = 0.0; scale = z
    c = e.get("crop")
    if c and any(abs(v) > 0.6 for v in c):
        x0, x1, y0, y1 = c[0] / L.W, 1 - c[1] / L.W, c[2] / L.H, 1 - c[3] / L.H
        if x1 - x0 > 0.01 and y1 - y0 > 0.01:
            crop = (x0, y0, x1, y1); f2 = min(L.W / ((x1 - x0) * w), L.H / ((y1 - y0) * h)); scale = z * fit / f2
            dx = ((x0 + x1) / 2 - 0.5) * w * fit * z; dy = ((y0 + y1) / 2 - 0.5) * h * fit * z
    px = float(e.get("pan", 0.0)) * fw / L.W + dx; py = float(e.get("tilt", 0.0)) * fh / L.H - dy
    return scale, px / (L.W / 2), py / (L.H / 2), -float(e.get("rot", 0.0)), crop


def _lanes(items):
    """items = [(start, end, payload)] of one logical track -> list of lanes without overlaps"""
    lanes = []
    for it in sorted(items, key=lambda i: i[0]):
        for ln in lanes:
            if ln[-1][1] <= it[0]:
                ln.append(it); break
        else:
            lanes.append([it])
    return lanes


def build(name=None, subtitles="image"):
    from . import looks as LOOKS, resolve as R
    L.check_built()
    E = json.load(open(L.DD + "/edl.json")); stems = json.load(open(L.DD + "/stems.json")); fps = E["fps"]
    jobs = {j["name"]: j for j in json.load(open(L.DD + "/gfx_jobs.json")).get("jobs", [])} if os.path.exists(L.DD + "/gfx_jobs.json") else {}
    us = lambda f: int(f * 1e6 / fps + 1e-6)
    med = Media(L.SLUG); D = Draft(name or L.TITLE, L.W, L.H, fps); notes = []; photos = R.photo_assets(E)
    missing = [p for p in list(stems.values()) + [os.path.join(L.GFX_OUT, o["png"] + "." + o.get("ext", "png")) for o in E["ov"]] if not os.path.exists(p)]
    if missing:
        raise SystemExit("files missing on disk (run edit_build first): " + ", ".join(missing[:6]))
    cubes = {}

    def cube(look):
        if look not in cubes:
            cubes[look] = med.put(LOOKS.cube_path(look), f"look_{look}.cube")
        return cubes[look]

    def material(e):
        """-> (material id, source start us, speed, w, h, is_still)"""
        k, cid = e["k"], e["cid"]; x = float(e.get("x", 1.0))
        if k == "p":
            from PIL import Image
            src = os.path.join(L.GFX_OUT, photos[cid] + ".jpg"); w, h = Image.open(src).size
            return (lambda crop: D.video(med.put(src), "photo", w=w, h=h, crop=crop)), 0, 1.0, w, h, True
        if k == "c":
            return (lambda crop: D.video(med.put(os.path.join(L.GFX_OUT, cid + ".png")), "photo", w=L.W, h=L.H, crop=crop)), 0, 1.0, L.W, L.H, True
        if k == "m":
            src = os.path.join(L.GFX_OUT, cid + ".mp4"); d = float(L.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", src], text=True).stdout)
            return (lambda crop: D.video(med.put(src), "video", us(d * fps), L.W, L.H, False, crop=crop)), us(e["s"]), x, L.W, L.H, False
        c = L.CLIPS[cid]; w, h = c["w"], c["h"]; safe = cid.replace(":", "_")
        if k == "f":
            dst = os.path.join(med.dir, f"freeze_{safe}_{e['s']}.jpg")
            if not os.path.exists(dst):
                L.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{e['s'] / fps:.4f}", "-i", L.FILES[cid], "-frames:v", "1", "-q:v", "2", dst])
            return (lambda crop: D.video(dst, "photo", w=w, h=h, crop=crop)), 0, 1.0, w, h, True
        if x < 0:                                              # CapCut cannot be told to reverse from outside: use a reversed copy of just this range
            a = (e["s"] + e["n"] - e["n"] * abs(x)) / fps; b = (e["s"] + e["n"]) / fps; dst = os.path.join(med.dir, f"rev_{safe}_{int(a * 1000)}_{int(b * 1000)}.mp4")
            if not os.path.exists(dst):
                L.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, a):.4f}", "-t", f"{b - max(0, a):.4f}", "-i", L.FILES[cid], "-vf", "reverse", "-an", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", dst])
            return (lambda crop: D.video(dst, "video", us((b - a) * fps), w, h, False, crop=crop)), 0, abs(x), w, h, False
        name_ = os.path.basename(L.FILES[cid]) if ":" not in cid else safe + "_" + os.path.basename(L.FILES[cid])
        return (lambda crop: D.video(med.put(L.FILES[cid], name_), "video", us(L.clip_dur(cid) * fps), w, h, bool(c.get("audio")), crop=crop)), us(e["s"]), x, w, h, False

    def alpha_keys(n, a, fi, fo, src, sp):
        if not fi and not fo:
            return []
        fi = min(fi, n // 2); fo = min(fo, n - fi); pts = [(0, 0.0), (fi, a)] if fi else [(0, a)]
        pts += [(n - fo, a), (n, 0.0)] if fo else [(n, a)]
        out = []
        for t, v in pts:
            if not out or out[-1][0] != t:
                out.append((t, v))
        return [kf("KFTypeAlpha", [(src + int(us(t) * sp), v) for t, v in out])]

    base = sorted([e for e in E["v"] if e["trk"] == 1], key=lambda e: e["r"]); fades = {}
    for i, e in enumerate(base):                               # transitions sit at the start of an event
        prev = base[i - 1] if i and base[i - 1]["r"] + base[i - 1]["n"] == e["r"] else None; tr = e.get("tr")
        if tr == "dis" and prev is not None:
            px = float(prev.get("x", 1.0)); ok = prev["k"] in "pcf" or (prev["k"] == "v" and px > 0 and (prev["s"] + (prev["n"] + DIS) * px) / fps < L.clip_dur(prev["cid"]) - 0.05)
            if ok:
                e["_dis"] = prev; continue
            tr = "dip"; notes.append(f"dissolve at {e['r'] / fps:.1f}s became a dip to black (the outgoing shot has no spare frames after its end)")
        if tr in ("dis", "dip"):
            fades.setdefault(id(e), [0, 0])[0] = DIP
            if prev is not None:
                fades.setdefault(id(prev), [0, 0])[1] = DIP

    def place(track, e, r=None, n=None, s_off=0, alpha=None, extra_fade=None, static_push=False):
        mk, src, sp, w, h, still = material(e); scale, x, y, rot, crop = _geom(e, w, h); r = e["r"] if r is None else r; n = e["n"] if n is None else n
        src += int(us(s_off) * sp) if not still else 0; a = float(e.get("op", 100)) / 100 if alpha is None else alpha
        fi, fo = extra_fade if extra_fade else ([max(p, q) for p, q in zip(e.get("fade", [0, 0]), fades.get(id(e), [0, 0]))])
        keys = alpha_keys(n, a, fi, fo, src, sp)
        if e.get("dz"):
            if static_push: scale *= PUSH
            else: keys.append(kf("KFTypeScaleX", [(src, scale), (src + int(us(n) * sp), scale * PUSH)]))
        seg = D.clip(track, mk(crop), us(r), us(r + n) - us(r), src=src, speed=sp, volume=0.0, scale=scale, x=x, y=y, rot=rot, alpha=a, flip=bool(e.get("flipx")), keys=keys)
        if e.get("look") and e["k"] != "c":
            D.lut(seg, cube(e["look"]), e["look"])
        if "cm" in e:
            notes.append(f"blend mode on the layer at {r / fps:.1f}s was not carried over (set it in CapCut: Video > Blend)")
        return seg

    # ---- tracks, bottom to top: picture, dissolves, layers, overlays; then text, then sound
    main = D.track("video", "Picture")
    for e in base:
        place(main, e)
    dis = [e for e in base if e.get("_dis")]
    if dis:
        def fills(p):                                          # does the outgoing shot cover the whole frame?
            if p["k"] in "cm": return True
            w, h = (L.CLIPS[p["cid"]]["w"], L.CLIPS[p["cid"]]["h"]) if p["k"] in "vf" else (lambda q: (q["w"], q["h"]))(L.PROJECT["photos"][p["cid"]])
            _, fw, fh = _fit(w, h); z = float(p.get("zoom", 1.0))
            return fw * z >= L.W - 1 and fh * z >= L.H - 1 and not any(p.get(k) for k in ("pan", "tilt", "rot")) and not any(abs(v) > 0.6 for v in p.get("crop", []))
        bare = [e for e in dis if not fills(e["_dis"])]
        if bare:                                               # a layer has no black bars of its own: put black under it so the next shot does not show at the sides
            from PIL import Image
            bp = os.path.join(med.dir, "black.png")
            if not os.path.exists(bp):
                Image.new("RGB", (L.W, L.H), (0, 0, 0)).save(bp)
            t = D.track("video", "Dissolve backing")
            for e in bare:
                D.clip(t, D.video(bp, "photo", w=L.W, h=L.H), us(e["r"]), us(e["r"] + DIS) - us(e["r"]), volume=0.0, keys=alpha_keys(DIS, 1.0, 0, DIS, 0, 1.0))
        t = D.track("video", "Dissolves")
        for e in dis:
            p = e["_dis"]; place(t, p, r=e["r"], n=DIS, s_off=p["n"], extra_fade=(0, DIS), static_push=True)
    for trk in sorted({e["trk"] for e in E["v"] if e["trk"] != 1}):
        for li, lane in enumerate(_lanes([(e["r"], e["r"] + e["n"], e) for e in E["v"] if e["trk"] == trk])):
            t = D.track("video", f"Layer {trk}" + (f".{li + 1}" if li else ""))
            for _, _, e in lane:
                place(t, e)
    texts = []; nov = 0
    for trk in sorted({o["trk"] for o in E["ov"]}):
        items = []
        for o in E["ov"]:
            if o["trk"] != trk:
                continue
            j = jobs.get(o["png"], {})
            said = o.get("sub") or (j.get("text") if j.get("kind") == "sub" else None)      # made by subs(), whatever the theme calls its kind
            if subtitles == "text" and said:
                texts.append((o["r"], o["r"] + o["n"], said))
            else:
                items.append((o["r"], o["r"] + o["n"], o))
        for li, lane in enumerate(_lanes(items)):
            t = D.track("video", f"Overlays {trk}" + (f".{li + 1}" if li else ""))
            for _, _, o in lane:
                mov = o.get("ext") == "mov"; path = med.put(os.path.join(L.GFX_OUT, o["png"] + (".mov" if mov else ".png"))); src = us(o.get("s", 0)) if mov else 0
                mat = D.video(path, "video", us(o.get("s", 0) + o["n"]) + US, L.W, L.H, False) if mov else D.video(path, "photo", w=L.W, h=L.H)
                D.clip(t, mat, us(o["r"]), us(o["r"] + o["n"]) - us(o["r"]), src=src, volume=0.0, alpha=float(o.get("op", 100)) / 100,
                       keys=alpha_keys(o["n"], float(o.get("op", 100)) / 100, o.get("fi", 0), o.get("fo", 0), src, 1.0)); nov += 1
                if "cm" in o:
                    notes.append(f"blend mode on the overlay at {o['r'] / fps:.1f}s was not carried over")
    for li, lane in enumerate(_lanes(texts)):
        t = D.track("text", "Subtitles" + (f" {li + 1}" if li else ""))
        for a, b, txt in lane:
            D.text(t, txt, us(a), us(b) - us(a))
    for key, label in (("music", "Music"), ("voice", "Original audio"), ("sfx", "Sound effects"), ("narr", "Narrator")):
        if key in stems:
            d = float(L.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", stems[key]], text=True).stdout)
            D.clip(D.track("audio", label), D.audio(med.put(stems[key]), int(d * 1e6)), 0, min(int(d * 1e6), us(E["total"])))
    path = D.write()
    st = R.state().get("state", {"tag": "a", "imported": []}); tag = E.get("tag", "a")     # the next compile uses new file names, as after a Resolve build
    if tag not in st["imported"]:
        st["imported"].append(tag)
    st["tag"] = R.next_tag(max(st["imported"], key=lambda t: (len(t), t)))
    R.save_state(state=st, capcut={"draft": os.path.basename(path), "path": path, "media": med.dir})
    c = D.content(); nseg = {t["name"]: len(t["segments"]) for t in c["tracks"]}
    print(f"CapCut project written: {os.path.basename(path)}\n  {path}")
    print(f"  length {c['duration'] / 1e6:.2f}s (edit list {E['total'] / fps:.2f}s); tracks bottom to top: " + ", ".join(f"{k} {v}" for k, v in nseg.items()))
    print(f"  media in {med.dir}: {med.n} files placed" + (f"; {med.copied / 1e6:.0f} MB really copied (the footage is on another disk)" if med.copied else " as clones (no extra disk space)"))
    print(f"  looks: {', '.join(sorted(cubes)) or 'none'}; subtitles as {'editable CapCut text (' + str(len(texts)) + ')' if subtitles == 'text' else 'pictures'}")
    for n_ in sorted(set(notes)):
        print("  NOTE", n_)
    v = app_version()
    if v and v.split(".")[0] not in ("9",):
        print(f"  NOTE this CapCut is version {v}; the project format was tested with 9.5")
    print("Next: CapCut shows the project on its home screen at once (no restart). Open it, look it over, press Export at the project's own size and frame rate\n"
          f"({L.W}x{L.H}, {('%.2f' % fps).rstrip('0').rstrip('.')} fps, H.264: another frame rate makes render_verify's frame count wrong),\n"
          "then check the exported file with render_verify(folder, path=<the exported file>). Deleting the CapCut project and the media folder above removes everything this made.")
    return path


def status():
    v = app_version(); print("CapCut:", f"installed, version {v}" if v else "not found in /Applications")
    print("project folder:", DRAFTS, "(found)" if os.path.isdir(DRAFTS) else "(missing: open CapCut once)")
    if os.path.isdir(DRAFTS):
        print("projects:", len([d for d in os.listdir(DRAFTS) if os.path.exists(os.path.join(DRAFTS, d, "draft_info.json"))]))
    print("running:", "yes" if subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True).returncode == 0 else "no (it does not need to be: CapCut reads its project folder when it starts; only the running case was tested)")
    print("media folder for projects made here:", media_root())
    print("Can do from outside: write a complete, editable project. Cannot: press Export, or use CapCut's own effects, filters, transitions and text templates\n"
          "(those are added by hand in the app).")


def listing():
    rows = []
    for d in os.listdir(DRAFTS) if os.path.isdir(DRAFTS) else []:
        f = os.path.join(DRAFTS, d, "draft_meta_info.json")
        if os.path.exists(f):
            try:
                m = json.load(open(f)); rows.append((m.get("tm_draft_modified", 0), d, m.get("tm_duration", 0)))
            except Exception:
                rows.append((0, d, 0))
    for mod, d, dur in sorted(rows, reverse=True):
        print(f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(mod / 1e6)) if mod else '?':16s}  {dur / 1e6:8.1f}s  {d}")


def inspect(name):
    f = os.path.join(DRAFTS, name, "draft_info.json")
    if not os.path.exists(f):
        raise SystemExit(f"no CapCut project named {name!r}")
    try:
        J = json.load(open(f))
    except Exception:
        raise SystemExit("this project file is not plain JSON (encrypted by a newer CapCut?)")
    mats = {m["id"]: m for k in ("videos", "audios", "texts") for m in J["materials"].get(k, [])}
    print(f"{name}: {J['duration'] / 1e6:.2f}s, {J['canvas_config']['width']}x{J['canvas_config']['height']} at {J['fps']:.3f} fps, saved by CapCut {J.get('last_modified_platform', {}).get('app_version')}")
    for t in J["tracks"]:
        segs = t["segments"]; print(f"  {t['type']:6s} {t.get('name') or '-':18s} {len(segs):4d} items")
        for s in segs[:400]:
            m = mats.get(s["material_id"], {}); tr = s["target_timerange"]
            print(f"      {tr['start'] / 1e6:8.2f} +{tr['duration'] / 1e6:6.2f}  {m.get('material_name') or m.get('name') or 'text'}" + (f"  x{s['speed']:g}" if s.get("speed", 1) != 1 else "")
                  + (f"  keys {len(s['common_keyframes'])}" if s.get("common_keyframes") else ""))


def main():
    a = sys.argv[1:]; cmd = a[0] if a else "status"
    if cmd == "status": status()
    elif cmd == "list": listing()
    elif cmd == "inspect": inspect(a[1])
    elif cmd == "build":
        opts = [x for x in a[1:] if x.startswith("--")]; rest = [x for x in a[1:] if not x.startswith("--")]
        build(rest[0] if rest else None, "text" if "--text-subtitles" in opts else "image")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
