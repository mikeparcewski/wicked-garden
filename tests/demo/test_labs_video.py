"""The optional Labs presentation uses the existing recorder, its policies and its chapter metadata."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess

import pytest

from tests.demo.test_demo_record import DEMO, _check, _node, _run, _story, app, needs_deps, needs_node  # noqa: F401

SKIN = "wicked-labs"


@needs_node
@pytest.mark.parametrize("value", [None, False, 1, "", "wicked-labs ", "Wicked-Labs", ["wicked-labs"],
                                  {"name": "wicked-labs"}, "./wicked-labs", "https://example.org/skin.css",
                                  "<script>alert(1)</script>"])
def test_json_refuses_every_other_shape_or_location(value):
    story, chapters = _story([{"hold": {"ms": 100}}])
    result = _check(dict(story, skin=value), chapters)
    assert (result.get("code"), result.get("where")) == ("storyline_refused", "storyline.skin")


@needs_node
def test_selection_survives_approval_data_and_only_uses_packaged_assets():
    out = json.loads(_node(r"""
        import { checkStoryline, compileStoryline } from './storyline-data.mjs';
        import { fetchVideoPalette } from './palette.mjs';
        import { stageHtml } from './stage.mjs';
        const nav = { appOrigin: 'http://127.0.0.1:4040', launchPath: '/app' };
        const plan = [{key:'01-board', title:'Board'}];
        const input = {title:'Demo', skin:'wicked-labs', ready:{text:'Board'}, brand:{name:'<b>Demo</b>',accent:'#ffffff'},
          intro:{title:'<img src="x">', ms:2200}, segments:[{...plan[0], steps:[{hold:{ms:200}}]}] };
        const story = compileStoryline(checkStoryline(input, plan, nav), nav);
        let asked = 0, card;
        const chosen = await fetchVideoPalette({ skin:story.skin, env:{WICKED_CREW_URL:nav.appOrigin}, fetchImpl:()=>{ asked++; } });
        const html = stageHtml({...story.brand,logoSvg:'<script>bad()</script>'}, nav.appOrigin, undefined, {skin:story.skin});
        await story.segments[0].run({card:html=>{card=html}});
        console.log(JSON.stringify({
          chosen:chosen.source, asked, dark:html.includes('--bg:#141414'), yellow:html.includes('--brand:rgb(255,218,25)'),
          local:!html.includes('https:') && !html.includes('fonts.google'),
          faces:html.match(/data:font\/woff2/g)?.length, art:html.match(/data:image\/svg/g)?.length,
          safe:html.includes('&lt;b&gt;Demo&lt;/b&gt;') && !html.includes('bad()') && !card.includes('<img'),
          unnamed:!('skin' in compileStoryline(checkStoryline({...input,skin:undefined},plan,nav),nav))
        }));
    """))
    assert out == dict(chosen=SKIN, asked=0, dark=True, yellow=True, local=True, faces=2, art=2, safe=True, unnamed=True)


@needs_node
def test_the_demo_brief_examples_compile_as_default_and_explicitly_branded_stories():
    """Exercise the exact examples the crew plan seat reads, including the data parser used after approval."""
    cases = json.loads(_node(r"""
        import { readFileSync } from 'node:fs';
        import { parseStoryline, compileStoryline } from './storyline-data.mjs';
        const guide = readFileSync('../../skills/demo/refs/storyline-json.md','utf8');
        const [base, request] = [...guide.matchAll(/```json\s+([\s\S]*?)\s*```/g)].map(m=>JSON.parse(m[1]));
        const chapters = JSON.stringify(base.segments.map(({key,title})=>({key,title})));
        const nav = {appOrigin:'http://127.0.0.1:4040',launchPath:'/app'};
        const compiled = [base, {...base,brand:{name:'Wicked Labs'}}, {...base,...request}].map(story=>{
          const text = JSON.stringify(story);
          const plan = compileStoryline(parseStoryline(text,chapters,nav),nav);
          return {skin:plan.skin, name:plan.brand?.name, keys:plan.segments.map(s=>s.key)};
        });
        console.log(JSON.stringify(compiled));
    """))
    keys = ["intro", "01-board"]
    assert cases == [{"keys": keys}, {"keys": keys, "name": "Wicked Labs"},
                     {"keys": keys, "name": "Escalations", "skin": SKIN}]


@needs_node
def test_modules_cannot_supply_an_unknown_skin():
    assert _node("""
        import { makeSegmentRecorder } from './record.mjs';
        try { makeSegmentRecorder({story:{ skin:'script-file', segments:[{key:'demo'}] }}); }
        catch (e) { console.log(e.message); }
    """).strip().startswith("storyline.skin")


@needs_node
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="the recorder requires ffmpeg")
@pytest.mark.parametrize("prior,current", [(None, SKIN), (SKIN, None)])
def test_a_stitch_refuses_a_stale_skin_in_either_direction(tmp_path, prior, current):
    segment = tmp_path / "segments" / "demo"
    segment.mkdir(parents=True)
    (segment / "guard.json").write_text(json.dumps({"skin": prior} if prior else {}))
    (segment / "segment.mp4").write_bytes(b"stale master")
    module = tmp_path / "story.mjs"
    selection = {"skin": current} if current else {}
    story = {"baseUrl": "http://127.0.0.1:9991", "segments": [{"key": "demo", "title": "Test"}], **selection}
    module.write_text("export default " + json.dumps(story))
    env = {k: v for k, v in os.environ.items() if k not in ("WICKED_CREW_URL", "WICKED_CREW_API")}
    def invoke(action):
        return subprocess.run(["node", str(DEMO / "record.mjs"), str(module), action, "--out", str(tmp_path)],
                              capture_output=True, text=True, env=env, timeout=30)

    listing = invoke("--list")
    assert listing.returncode == 0 and "skin changed" in listing.stdout
    if current:
        assert "palette: wicked-labs" in listing.stdout
    for action in ("--stitch", "--reencode"):
        run = invoke(action)
        assert run.returncode != 0 and "skin_changed" in run.stderr
    assert not (tmp_path / "demo.mp4").exists()


@needs_node
@pytest.mark.parametrize("skin", [None, SKIN])
def test_a_take_names_its_skin_before_the_browser_opens(tmp_path, skin):
    # The getter runs where the browser would open: what is on disk then is what a killed take leaves.
    seen = json.loads(_node(f"""
        import fs from 'node:fs';
        import path from 'node:path';
        import {{ makeSegmentRecorder }} from './record.mjs';
        const dir = {json.dumps(str(tmp_path))}, file = path.join(dir, 'demo', 'skin.json');
        fs.mkdirSync(path.join(dir, 'demo'));
        fs.writeFileSync(path.join(dir, 'demo', 'guard.json'), JSON.stringify({{ take: 1, skin: 'an-older-take' }}));
        let seen = null;
        const story = {{ ...{json.dumps({"skin": skin} if skin else {})}, segments: [{{ key: 'demo', title: 'Test', run() {{}} }}],
          get startPath() {{ seen = JSON.parse(fs.readFileSync(file, 'utf8')); throw new Error('stop here'); }} }};
        const record = makeSegmentRecorder({{ story, baseUrl: 'http://127.0.0.1:9', ffmpeg: 'ffmpeg', brand: {{ name: 'x' }}, segmentsDir: dir }});
        await record(story.segments[0]).catch(() => {{}});
        console.log(JSON.stringify(seen));
    """).strip().splitlines()[-1])
    assert seen == {"take": 2, "skin": skin}


@needs_node
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="the recorder requires ffmpeg")
@pytest.mark.parametrize("recorded", [None, SKIN])
def test_a_killed_take_is_re_encoded_only_with_its_own_skin(tmp_path, recorded):
    segment = tmp_path / "segments" / "demo"
    segment.mkdir(parents=True)
    (segment / "skin.json").write_text(json.dumps({"skin": recorded}))
    (segment / "timeline.json").write_text("{}")  # no guard.json: the take never finished
    env = {k: v for k, v in os.environ.items() if k not in ("WICKED_CREW_URL", "WICKED_CREW_API")}
    for current in (None, SKIN):
        module = tmp_path / f"story-{current}.mjs"
        module.write_text("export default " + json.dumps({
            "baseUrl": "http://127.0.0.1:9991", "segments": [{"key": "demo", "title": "Test"}],
            **({"skin": current} if current else {})}))
        run = subprocess.run(["node", str(DEMO / "record.mjs"), str(module), "--reencode", "--out", str(tmp_path)],
                             capture_output=True, text=True, env=env, timeout=30)
        assert ("skin_changed" in run.stderr) is (current != recorded), run.stderr


@needs_node
@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg/ffprobe")
def test_stitch_does_not_reuse_the_previous_guard_after_an_interrupted_retake(tmp_path):
    # The clip stands in for the segment recovered by --reencode after take 2 was interrupted.
    segment = tmp_path / "segments" / "demo"
    segment.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=32x32:d=1", "-c:v", "mpeg4",
                    str(segment / "segment.mp4")], check=True, timeout=30)
    module = tmp_path / "story.mjs"
    module.write_text("export default " + json.dumps({
        "baseUrl": "http://127.0.0.1:9991", "segments": [{"key": "demo", "title": "Test"}]}))
    env = {k: v for k, v in os.environ.items() if k not in ("FFMPEG", "WICKED_CREW_URL", "WICKED_CREW_API")}
    (segment / "guard.json").write_text(json.dumps({"take": 1, "failed": False, "readOnly": True, "blocked": []}))

    def stitch():
        subprocess.run(["node", str(DEMO / "record.mjs"), str(module), "--stitch", "--out", str(tmp_path)],
                       check=True, env=env, timeout=30)
        return json.loads((tmp_path / "recording.json").read_text())

    verified = {"readOnly": True, "segments": {"demo": "read-only"}}
    assert stitch() == verified  # older recording without skin.json
    marker = segment / "skin.json"
    marker.write_text(json.dumps({"take": 1, "skin": None}))
    assert stitch() == verified
    marker.write_text(json.dumps({"take": 2, "skin": None}))
    assert stitch() == {"readOnly": False, "segments": {"demo": "unknown"}}


@needs_node
def test_labels_can_use_the_empty_margin_when_all_sides_are_occupied():
    choices = json.loads(_node("""
        import { placeLabel } from './label-place.mjs';
        const request = {box:{x:470,y:360,width:84,height:40}, label:{width:145,height:32}, pad:8,
          frame:{top:60,left:160,right:1760,bottom:920}, texts:[{x:162,y:60,width:1500,height:790}]};
        console.log(JSON.stringify([
          placeLabel({...request,margin:true}),placeLabel({...request,margin:true},'below'),
          placeLabel({...request,margin:true,texts:[]}),placeLabel({...request,margin:true,texts:[]},'below'),
          placeLabel({...request,margin:true,frame:{top:355,bottom:406,left:458,right:570}}),
          placeLabel(request)
        ]));
    """))
    assert choices == ["margin", "margin", "above", "below", "margin", "above"]


@needs_deps
def test_cards_and_annotations_fit_and_load_offline():
    result = json.loads(_node("""
        import { stageHtml } from './stage.mjs';
        import { loadChromium } from './_playwright.mjs';
        const b = await (await loadChromium()).launch();
        try {
          const page = await b.newPage({viewport:{width:1920,height:1080}});
          const requests = [];
          await page.route('**/*',route=>{requests.push(route.request().url());return route.abort();});
          await page.setContent(stageHtml({name:'Example product'}, 'about:blank', undefined, {skin:'wicked-labs'}));
          const checks = await page.evaluate(async () => {
            await document.fonts.ready;
            const box = sel => document.querySelector(sel).getBoundingClientRect();
            const s = window.__stage;
            const content = document.querySelector('#card .in');
            const cardFits = () => {
              const rect = box('#card .in');
              return rect.height <= 740 && content.scrollHeight <= 740
                  && content.scrollWidth <= content.clientWidth
                  && box('.labs-head').bottom < rect.top && rect.bottom < 1080;
            };
            s.card('<div data-logo></div><h1>Use the same source</h1><p>Share the result.</p>');
            const titleFits = cardFits();
            s.card('<div class="seg"><div class="num">03</div><div><h1>Use the same source</h1></div></div>');
            const chapterFits = cardFits() && box('.num').right < box('h1').left;
            s.card('<div class="seg"><div class="num">12</div><div><h1>'+'Review '.repeat(18)+'</h1></div></div>');
            const longChapterFits = box('.num').height < 150 && box('.num').right < box('h1').left
                && cardFits();
            const tooTall = html => {
              try { s.card(html); return false; }
              catch (e) {
                if (!e.message.startsWith('Shorten the card') || content.offsetHeight <= 740) throw e;
                return true;
              }
            };
            // The same unbroken words can wrap to different line counts on different hosts.
            const words = '<h1>'+'W'.repeat(200)+'</h1><p>'+'W'.repeat(500)+'</p>';
            const wrappedCardSafe = tooTall(words) || cardFits();
            // At 56px with line-height 1.07, 12 dense lines take 719px and 16 take 959px.
            const heading = lines => '<h1>'+Array(lines).fill('Review').join('<br>')+'</h1>';
            s.card(heading(12));
            const denseCardFits = content.classList.contains('dense') && cardFits();
            const longCardRefused = tooTall(heading(16));
            s.card(null);
            s.path('/workspace/'+'source'.repeat(70));
            s.speed(true,16,'Loading '.repeat(10));
            const speedFits = box('#url').right + 12 < box('#speed').left && box('#speed').bottom < box('#app').top;
            s.speed(false);
            s.progress(12,10,'Chapter 11 of 12 · ' + 'Check '.repeat(31));
            s.caption({kicker:'Details', title:'Compare the first proposal to the revised plan',
                       body:'Review the changes in order, then choose which version to keep.'});
            const {left,right,top,bottom}=box('#win');
            const appVisible = right-left===1600 && bottom-top===900 && box('#band').top>bottom
                && box('#app').left===left && box('#app').right===right && box('#app').bottom===bottom
                && getComputedStyle(document.querySelector('#app')).backgroundColor === 'rgb(255, 255, 255)';
            const bandFits = box('.cap').bottom<1080 && box('#chap').bottom<1080 && box('.cap').right<box('#brand').left;
            const margins = [160,1720].map(x=>{
              s.highlight({x,y:60,width:40,height:40},'Label '.repeat(20),'margin');
              const m = box('#labs-point');
              return (m.left>=right||m.right<=left)&&m.top>=0&&m.bottom<=bottom&&m.left>=0&&m.right<=1920;
            });
            s.highlight(null);
            const cleared = document.querySelector('#labs-point').hidden;
            let refused = false;
            try{s.caption({kicker:'A',title:'B'.repeat(200),body:'C'.repeat(500)})}catch(e){refused=e.message.includes('Shorten')}
            return {titleFits,chapterFits,longChapterFits,wrappedCardSafe,denseCardFits,longCardRefused,
              speedFits,appVisible,bandFits,margins,cleared,refused,
              faces:[...document.fonts].filter(f=>f.family==='Wicked Sans'&&f.status==='loaded').length};
          });
          console.log(JSON.stringify({checks,requests}));
        } finally { await b.close(); }
    """))
    assert result["requests"] == []
    assert result["checks"] == dict(titleFits=True, chapterFits=True, longChapterFits=True,
                                    wrappedCardSafe=True, denseCardFits=True, longCardRefused=True,
                                    speedFits=True, appVisible=True, bandFits=True,
                                    margins=[True, True], cleared=True, refused=True, faces=2)


@needs_deps
def test_approved_data_records_a_read_only_branded_chapter(app, tmp_path):  # noqa: F811
    origin, seen = app
    story = {"skin": SKIN, "title": "Board demo", "ready": {"role": "heading", "name": "Demo board"},
             "intro": {"title": "Review one ticket", "body": "Synthetic sample", "ms": 1900},
             "segments": [{"key": "01-board", "title": "Open details", "steps": [
                 {"caption": {"kicker": "Tickets", "title": "Read the details before deciding", "readMs": 650}},
                 {"point": {"target": {"button": "Open details"}, "label": "Open details"}},
                 {"click": {"target": {"button": "Open details"}}},
                 {"unpoint": {}}, {"waitVisible": {"target": {"text": "Details shown"}}},
                 {"hold": {"ms": 900}},
             ]}], "closing": {"title": "Details in view", "ms": 1900}}
    env = {k: v for k, v in os.environ.items() if k == "WICKED_DEMO_DEPS"}
    result = _run("record", tmp_path, origin, story=story, extra_env=env)
    assert result["overall"] == "PASS", result
    approved = (tmp_path / "snap" / "storyline.json").read_bytes()
    assert result["storyline_sha"] == hashlib.sha256(approved).hexdigest() and json.loads(approved)["skin"] == SKIN
    assert result["read_only"] and result["blocked"] == []
    assert [c["title"] for c in result["ffprobe"]["chapters"]] == ["Introduction", "Open details"]
    for key in ("intro", "01-board"):
        guard = json.loads((tmp_path / "root" / "demo-video" / "segments" / key / "guard.json").read_text())
        assert guard["skin"] == SKIN and not guard["failed"] and guard["readOnly"]
    assert all(not line.startswith("POST") for line in seen)
