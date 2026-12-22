from copy import deepcopy
import json

from bs4 import BeautifulSoup
import pytest

from core.final_candidate_selection import formal_score
from core.game_race_ui import build_view, document, frame_number
from core.prediction_table_ui import prediction_table_records
from core.race_explorer_common import index_html, number_badge, value
from core.race_explorer_columns import columns, records as comparison_records
from core.course_evidence_comparison import live_projection

def live_columns(view):
    return live_projection(view, columns(view), comparison_records(view))[0]
from core.race_explorer_ui import lineup_html


def field(mode='jra', count=9):
    info = dict(race_id='202610220101', race_date='2026-10-22',
                venue='東京', surface='ダート', distance=1600)
    rows = [dict(馬番=i, 馬名=f'保存馬{i}', 枠番=(i % 8) + 1,
                 jra_top5_score=100 - i + .25, jra_top5_rank=i,
                 nar_top5_order_score=100 - i + .25,
                 nar_final_rank=i if i <= 5 else None,
                 pure_ability_top5_group=i <= 5,
                 ver3_ability_core=85 - i, market_ability_rank=i,
                 netkeiba_corner4_rank=i, netkeiba_running_style='先',
                 netkeiba_pace='M', 距離指数=80 - i, コース指数=70 - i,
                 平均指数=60 - i, 最高指数=75 - i,
                 _past_runs=[dict(label=label, race_date=day, racecourse='東京',
                                  surface='ダート', distance=1600, position=finish,
                                  value=score, turn='左')
                             for label, day, finish, score in [
                                 ('前走', '2026-10-01', 2, 60 - i),
                                 ('2走前', '2026-09-01', 3, 65 - i),
                                 ('3走前', '2026-08-01', 4, 70 - i)]])
            for i in range(1, count + 1)]
    records = prediction_table_records(rows, rows, info, mode)
    return rows, records, info, build_view(rows, records, rows, mode, info)


@pytest.mark.parametrize('mode,count', [(mode, count) for mode in ('jra','nar') for count in (12,16,18)])
def test_normal_layout_full_field_manual_checks_and_source_nonmutation(mode, count):
    rows, records, info, view = field(mode, count)
    saved = deepcopy((rows, records, info, view))
    # Deliberately scramble input order; the main table starts in horse order.
    shown = list(reversed(view))
    doc = BeautifulSoup(document(shown, info['race_id']), 'html.parser')
    assert (rows, records, info, view) == saved
    section_order = [heading.text for heading in doc.select(
        '.overview-accordion > summary .overview-title, #lineup-workspace h2')]
    assert section_order == ['全頭予想・比較一覧', 'レース展開予想', 'AI評価の見える化']
    overviews=doc.select('details.overview-accordion')
    assert [panel['id'] for panel in overviews]==['race-development','race-ability']
    assert not doc.select('#race-pickup, .pickup-card')
    assert doc.select_one('#course-research-best')
    for panel in overviews:
        assert not panel.has_attr('open') and not panel.has_attr('name')
        assert panel.has_attr('data-persist-panel')
        summary=panel.select_one('summary')
        assert summary.select_one('.overview-description').text.strip()
        assert not summary.select('[data-horse-open], .number-badge, .metric-number')
        assert all(horse['name'] not in summary.text for horse in view)
    lineup = doc.select_one('#lineup-workspace')
    runners = lineup.select('tbody tr[data-horse]')
    assert [row['data-horse'] for row in runners] == [str(i) for i in range(1, count + 1)]
    checks = lineup.select('input[type="checkbox"][data-user-check]')
    assert len(checks) == count
    assert all(not check.has_attr('checked') and check.has_attr('aria-label') for check in checks)
    assert [option['value'] for option in lineup.select('#lineup-filter option')] == ['all', 'selected']
    assert lineup.select_one('#clear-user-selection').text == '選択クリア'
    evaluation_toggle = lineup.select_one('#lineup-evaluation-visible')
    assert evaluation_toggle['type'] == 'checkbox' and not evaluation_toggle.has_attr('checked')
    for key in ('ability', 'evidence_ai_points', 'evidence_formal_rank', 'evidence_base_mix'):
        assert lineup.select_one(f'#lineup-sort option[value="{key}"]')
        assert lineup.select_one(f'th[data-column="{key}"]')
        assert all(row.select_one(f'td.col-{key}') for row in runners)
    assert '--evaluation-width:' in lineup.select_one('.explorer-table')['style']
    assert '--evaluation-mobile-width:' in lineup.select_one('.explorer-table')['style']
    assert not lineup.select_one('#lineup-sort option').has_attr('disabled')
    assert [option['value'] for option in lineup.select('#lineup-sort option')] == [
        'no', 'ability', 'ability_rank', 'evidence_formal_rank', 'evidence_ai_points', 'evidence_base_mix', 'corner', 'evidence_late_count', 'evidence_clock']
    assert lineup.select_one('.explorer-table-scroll')['tabindex'] == '0'
    for row in runners:
        assert len(row.select('.col-user,.col-number,.col-name')) == 3
        assert row.select_one('.col-name button[data-horse-open]')['data-horse-open'] == row['data-horse']
    headers = [header.select_one('.column-label').text for header in lineup.select('th')]
    assert headers[headers.index('3走前'):headers.index('3走前')+5] == ['3走前', '2走前', '前走', '3走平均', '★最高指数']
    assert ('調教' in headers) == (mode == 'jra')
    specs=live_columns(view)
    keys=[spec['key'] for spec in specs]
    table_keys=[spec['key'] for spec in specs if not spec.get('table_hidden')]
    assert [header['data-column'] for header in lineup.select('th')]==table_keys
    assert not lineup.select('th.col-popularity, td.col-popularity')
    assert lineup.select_one('#lineup-sort option[value="evidence_ai_points"]').text == '独立AI馬券内参考値'
    assert not lineup.select('.col-research_sabcd')
    assert [button['data-column-sort'] for button in lineup.select('[data-column-sort]')]==table_keys
    assert [button['data-column-filter'] for button in lineup.select('[data-column-filter]')]==table_keys
    assert [option['value'] for option in lineup.select('#filter-column option')]==keys
    assert {option['value'] for option in lineup.select('#lineup-sort option')}=={'no','ability','ability_rank','evidence_formal_rank','evidence_ai_points','evidence_base_mix','corner','evidence_late_count','evidence_clock'}
    assert not {'rank','ability_rank','distance_rank','course_rank'}.intersection(table_keys)
    assert 'age' not in table_keys and 'age' in keys
    assert {'ability_rank','distance_rank','course_rank'}.issubset(keys)
    assert not {'score','rank','reference_score'}.intersection(keys)
    assert all(len(row.select('td'))==len(headers) for row in runners)
    assert lineup.select_one('#filter-min')['type']=='number'
    assert lineup.select_one('#filter-max')['type']=='number'
    assert lineup.select_one('#filter-text')['type']=='search'
    assert lineup.select_one('#clear-column-filters') and lineup.select_one('#active-column-filters')
    assert not lineup.select_one('#lineup-filters').has_attr('open')


@pytest.mark.parametrize('mode', ['jra', 'nar'])
def test_normal_workspace_hides_final_scores_and_shows_ten_independent_analyses(mode):
    _, _, info, view = field(mode)
    # Retaining saved B data must never make it the normal displayed model.
    for horse in view:
        horse['active_model'] = 'A'
        horse['model_b'] = {'score': 9999, 'rank': 1, 'version': 'saved-research'}
        horse['mark'] = '◎'
        horse['explorer_facts'].update(plus=['○ 保存済みの距離実績'], caution=['△ 保存済みの状態材料'])
    before = deepcopy(view)
    doc = BeautifulSoup(document(view, info['race_id']), 'html.parser')
    payload = json.loads(doc.select_one('#race-data').string)
    assert payload['active_model'] == 'A'
    assert payload['experience'] == 'race-comparison'
    assert [horse['sort']['score'] for horse in payload['horses']] == [formal_score(horse) for horse in view]
    assert payload['columns']==live_columns(view)
    assert all(horse['values']['user'] is False for horse in payload['horses'])
    assert [horse['values']['score'] for horse in payload['horses']]==[formal_score(horse) for horse in view]
    table_rows = doc.select('#lineup-workspace tr[data-horse]')
    assert not doc.select('.col-score,.col-rank,.col-reference_score')
    assert not doc.select('#lineup-sort option[value="score"],#filter-column option[value="reference_score"]')
    assert all('最終評価' not in row.get_text() for row in table_rows)
    analyses = doc.select_one('details#detail-analysis')
    assert not analyses.has_attr('open')
    assert len(analyses.select('[role="tab"]')) == 10
    assert [tab['data-tab'] for tab in analyses.select('[role="tab"]')] == [
        'corner', 'ability', 'course', 'distance', 'training',
        'star', 'away', 'average', 'materials', 'changes']
    assert len(payload['tabs']) == 10
    assert '最終候補' not in analyses.get_text() and '新AI総合' not in analyses.get_text()
    assert all(detail.find_parent(id='detail-analysis') is not None for detail in doc.select('.metric-comparison'))
    for section in (doc.select_one('#lineup-workspace'),):
        assert not section.select('.mark,.focus-badge,.medal-card,.candidate-group')
        for rank in section.select('.metric-rank'):
            rank.extract()  # Index ranks are distinct from hidden formal marks.
        assert not any(mark in section.text for mark in ('◎', '○', '▲', '✔', '△'))
    assert '保存済みの距離実績' in doc.select_one('#lineup-workspace').text
    assert not doc.select('input[name="research-model"], [data-model-switch]')
    assert view == before


def test_names_in_html_and_embedded_detail_json_remain_escaped():
    _, _, _, view = field(count=1)
    name = '</script><img src=x onerror="bad()">'
    view[0]['name'] = name
    view[0]['explorer_facts']['stable_comment_raw'] = '<script>bad()</script>\nコメント全文'
    doc = BeautifulSoup(document(view, 'race</script>key'), 'html.parser')
    assert not doc.select('img,[onerror],[onclick]')
    assert len(doc.select('script')) == 2
    payload = json.loads(doc.select_one('#race-data').string)
    assert payload['names'] == ['1 ' + name]
    detail = BeautifulSoup(payload['cards'][0], 'html.parser')
    assert not detail.select('script,img')
    assert name in detail.text
    assert detail.select_one('.detail-comment-original').text == '<script>bad()</script>\nコメント全文'
    assert 'horse-detail-1' == doc.select_one('#lineup-workspace [data-horse-open]')['aria-controls']


@pytest.mark.parametrize('raw', [float('inf'), -float('inf'), 'INF', '-Infinity', 'NaN'])
def test_common_values_never_display_nonfinite_indices(raw):
    assert value(raw) == '未取得'
    assert '未取得' in index_html({'value': raw, 'rank': 1})
    assert '位' not in index_html({'value': 50, 'rank': 1.5})
    assert '未取得' in index_html('invalid saved metric')


@pytest.mark.parametrize('aliases,expected', [
    ({'枠番': 3}, 3), ({'枠番': 3, 'frame_no': 3}, 3),
    ({'枠番': 3, 'frame_no': 4}, None),
    ({'枠番': 3, 'frame_no': 9}, None),
    ({'枠番': 3, 'frame_no': True}, None),
    ({'frame_no': 0}, None), ({'frame_no': 2.5}, None),
    ({'馬番': 8}, None), ({'枠番': None}, None),
])
def test_frame_aliases_are_explicit_consistent_and_in_range(aliases, expected):
    assert frame_number(aliases) == expected
    badge = BeautifulSoup(number_badge({'no': '18', 'frame': frame_number(aliases)}), 'html.parser').span
    assert badge.has_attr('style') == (expected is not None)


def test_verified_uploaded_frame_only_fills_missing_metadata_and_never_conflict():
    row = dict(馬番=1, 馬名='保存馬1')
    records = prediction_table_records([row], [row], {}, 'jra')
    frames = {'1': dict(frame=8, name='保存馬1')}
    assert build_view([row], records, [row], 'jra', frames=frames)[0]['frame'] == 8
    assert build_view([row], records, [row], 'jra', frames={'1': dict(frame=8, name='別馬')})[0]['frame'] is None
    for aliases in ({'枠番': 3, 'frame_no': 4}, {'枠番': 3, 'frame_no': 9}):
        conflicting = dict(row, **aliases)
        before = deepcopy((conflicting, frames))
        shown = build_view([conflicting], records, [conflicting], 'jra', frames=frames)
        assert shown[0]['frame'] is None
        assert (conflicting, frames) == before
    original, displayed = dict(row, 枠番=3), dict(row, 枠番=4)
    assert build_view([displayed], records, [original], 'jra', frames=frames)[0]['frame'] is None


def test_empty_main_table_has_controls_and_safe_header():
    doc = BeautifulSoup(lineup_html([]), 'html.parser')
    assert not doc.select('tr[data-horse], input[data-user-check]')
    assert doc.select_one('#lineup-filter')
    assert '全0頭' in doc.text


@pytest.mark.parametrize('mode', ['jra', 'nar'])
def test_dashboard_sabcd_and_second_look_are_in_mobile_main_detail_only(mode):
    from core.independent_ai_sabcd import annotate_view, MODEL_ID
    _, _, info, view = field(mode, 8)
    official = deepcopy([(h['no'], h['mark'], h['rank'], h['score'],
                          h.get('candidate_formal_score')) for h in view])
    source = {
        'status': 'reference', 'origin': 'new_prediction',
        'model_id': MODEL_ID, 'mode': mode, 'race_id': info['race_id'],
        'generated_at': '2026-10-22T08:00:00+09:00',
        'input': {
            'race_id': info['race_id'],
            'post_time': '2026-10-22T18:00:00+09:00',
            'horses': [
                dict(horse_no=int(h['no']), name=h['name'],
                     pure=75, distance_index=70, course_index=71,
                     recent3_mean=67, corner4=4, jockey_place_rate=25,
                     jockey_sample_size=30, rest_days=14, load_change=0)
                for h in view
            ],
        },
        'horses': [
            dict(horse_no=int(h['no']), name=h['name'], place=p)
            for h, p in zip(view, [.72, .54, .35, .21, .18, .11, .08, .02])
        ],
    }
    saved_source = deepcopy(source)
    annotate_view(view, source, race_id=info['race_id'])
    assert source == saved_source
    assert [(h['no'], h['mark'], h['rank'], h['score'],
             h.get('candidate_formal_score')) for h in view] == official
    doc = BeautifulSoup(document(view, info['race_id']), 'html.parser')
    headers = [t.text for t in doc.select('#lineup-workspace th .column-label')]
    assert "独立AI/ランク" not in headers
    assert "純能力" in headers
    assert headers.index("独立AI馬券内参考値") == headers.index("純能力") + 1
    assert not doc.select('#lineup-workspace .col-research_sabcd, #lineup-workspace .independent-sabcd')
    assert [row.select_one('.independent-ai-points').text for row in doc.select('#lineup-workspace tr[data-horse]')] == ['72.0', '54.0', '35.0', '21.0', '18.0', '11.0', '8.0', '2.0']
    assert [row.select_one('.independent-ai-position').text for row in doc.select('#lineup-workspace tr[data-horse]')] == [f'({i}位)' for i in range(1, 9)]
    assert not doc.select('#lineup-workspace [data-second-look]')
    payload = json.loads(doc.select_one('#race-data').string)
    detail_c = BeautifulSoup(payload['cards'][3], 'html.parser')
    detail_d = BeautifulSoup(payload['cards'][5], 'html.parser')
    assert detail_c.select_one('[data-second-look="previous-top3"]')
    assert detail_d.select_one('[data-second-look="previous-top3"]')
    assert detail_c.select_one('.detail-input-quality')
    assert '独立AI' in detail_c.select_one('.detail-model-grade').text
    detail_s = BeautifulSoup(payload['cards'][0], 'html.parser')
    assert not detail_s.select_one('[data-second-look="previous-top3"]')


def test_unverified_independent_ai_never_manufactures_mobile_grade():
    _, _, info, view = field('nar', 5)
    from core.independent_ai_sabcd import annotate_view, MODEL_ID
    source = {
        'status': 'reference', 'origin': 'new_prediction',
        'model_id': MODEL_ID, 'race_id': info['race_id'], 'mode': 'nar',
        'generated_at': '2026-10-22T19:00:00+09:00',
        'input': {'race_id': info['race_id'],
                  'post_time': '2026-10-22T18:00:00+09:00'},
        'horses': [
            dict(horse_no=int(h['no']), name=h['name'], place=.5) for h in view
        ],
    }
    before = deepcopy(view)
    annotate_view(view, source, race_id=info['race_id'])
    assert view == before
    doc = BeautifulSoup(document(view, info['race_id']), 'html.parser')
    assert all(t.text.strip() == '未取得'
               for t in doc.select('tr[data-horse] .col-research_sabcd'))


def test_saved_dated_same_course_index_restores_star_without_changing_prediction():
    from copy import deepcopy
    from core.race_condition_index_display import restore_display_indices, display_facts
    from core.race_explorer_columns import records
    horse = dict(no="2", mode="jra", name="test", star=dict(value=None, rank=None),
                 away=dict(value=None, rank=None), research_sabcd="B",
                 race_context=dict(race_date="2026-11-29", racecourse="東京", surface="ダ",
                                   distance="1600m", direction="左"),
                 explorer_facts=dict(metrics=dict(maximum=None), runs=[
                     dict(label="3走前", date="2026-04-25", venue="東京", surface="ダート", distance="1600m", turn="左", time_index=89),
                     dict(label="2走前", date="2026-10-11", venue="東京", surface="ダ", distance="1600m", turn="左", time_index=88),
                     dict(label="前走", date="2026-11-01", venue="東京", surface="ダ", distance="1600m", turn="左", time_index=103),
                 ]))
    other = deepcopy(horse)
    other["no"] = "3"
    other["explorer_facts"]["runs"][2].update(venue="中山", turn="右", time_index=110)
    original = deepcopy([horse, other])
    view = restore_display_indices([horse, other])
    cells = records(view)
    assert cells["2"]["maximum"] == cells["2"]["star"] == 103
    assert cells["2"]["star_rank"] == 1
    assert cells["2"]["run_latest_is_maximum"] is True
    assert cells["2"]["run_old_is_maximum"] is False
    assert cells["3"]["maximum"] == 89
    assert cells["3"]["away"] == 110
    assert cells["3"]["star_rank"] == 2
    assert display_facts(view[0])["runs"][2]["is_maximum"] is True
    assert [horse, other] == original
    assert view[0]["research_sabcd"] == "B"


def test_condition_index_display_does_not_invent_missing_surface_or_current_date():
    from copy import deepcopy
    from core.race_condition_index_display import restore_display_indices
    horse = dict(no="1", star=dict(value=None), away=dict(value=None),
                 race_context=dict(race_date="2026-11-29", racecourse="東京", surface="芝", distance=1600),
                 explorer_facts=dict(metrics=dict(maximum=None), runs=[
                     dict(label="前走", date="2026-11-01", venue="東京", surface="ダ", distance=1600, time_index=100),
                     dict(label="2走前", date="2026-11-29", venue="東京", surface="芝", distance=1600, time_index=99),
                     dict(label="3走前", date="2026-10-01", venue="東京", surface="未取得", distance=1600, time_index=98)]))
    result = restore_display_indices([horse])[0]["condition_index_display"]
    assert result["maximum"] is None
    assert result["star"]["value"] is None
    assert result["away"]["value"] is None
    saved = deepcopy(horse)
    saved["explorer_facts"]["metrics"]["maximum"] = 80
    assert restore_display_indices([saved])[0]["condition_index_display"]["maximum"] == 80


def test_final_display_recovers_star_from_saved_current_condition_aliases():
    from core.race_condition_index_display import restore_display_indices
    from core.race_explorer_columns import records
    horse = dict(no="2", mode="jra", name="test",
                 race_context=dict(race_date="2026-11-29", distance_label="ダ1600m"),
                 explorer_facts=dict(current_condition=dict(venue="東京競馬場", distance=1600, surface="ダ"),
                     metrics=dict(maximum=None), runs=[
                         dict(label="前走", date="2026-11-01", venue="東京", surface="ダ", distance="1600m", time_index=103)]))
    view = restore_display_indices([horse])
    row = records(view)["2"]
    assert row["maximum"] == row["star"] == 103
    assert row["run_latest_is_maximum"] is True
    assert view[0]["condition_index_display"]["status"] == "復元済み"
    assert horse["explorer_facts"]["metrics"]["maximum"] is None


def test_final_display_identifies_missing_current_metadata_without_guessing():
    from core.race_condition_index_display import restore_display_indices
    horse = dict(no="1", race_context=dict(race_date="2026-11-29", distance=1600),
                 explorer_facts=dict(metrics=dict(maximum=None), runs=[
                     dict(label="前走", date="2026-11-01", venue="東京", surface="ダ", distance=1600, time_index=103)]))
    overlay = restore_display_indices([horse])[0]["condition_index_display"]
    assert overlay["maximum"] is None
    assert "開催場" in overlay["status"]
    assert "芝ダート" in overlay["status"]


def test_wind_straight_label_is_not_course_rotation():
    from core.jra_notebook_logic import parse_course_text as jra
    from core.nar_notebook_logic import parse_course_text as nar
    for parse in (jra, nar):
        assert parse("14:50発走 / ダ1600m 左 / 予報 良 / 直線：弱横風")["direction"] == "左"
        assert parse("芝1800m 右 外 / 直線：左からの風")["direction"] == "右"
        assert parse("芝1000m 直線 / 直線：弱横風")["direction"] == "直"
        assert parse("障3000m 芝 ダート / 予報 良 / 直線：無風")["direction"] == ""


def test_actual_archive_wind_regression_restores_latest_star():
    from copy import deepcopy
    from core.race_condition_index_display import restore_display_indices
    from core.race_explorer_columns import records
    from core.race_explorer_ui import lineup_html
    from bs4 import BeautifulSoup
    horse = dict(no="2", name="サマーマッドネス", mode="jra",
                 race_context=dict(race_date="2026-11-30", racecourse="東京",
                    surface="ダ", distance=1600, direction="直", distance_label="ダ1600m",
                    raw="14:50発走 / ダ1600m 左 / 予報 良 / 直線：弱横風"),
                 explorer_facts=dict(metrics=dict(maximum=None), runs=[
                    dict(label="3走前", date="2026-04-25", venue="東京", surface="ダ", distance="1600m", turn="左", time_index=89),
                    dict(label="2走前", date="2026-10-11", venue="東京", surface="ダ", distance="1600m", turn="左", time_index=88),
                    dict(label="前走", date="2026-11-01", venue="東京", surface="ダ", distance="1600m", turn="左", time_index=103)]))
    before = deepcopy(horse)
    view = restore_display_indices([horse])
    assert view[0]["race_context"]["direction"] == "左"
    row = records(view)["2"]
    assert row["maximum"] == row["star"] == 103
    assert row["run_latest_is_maximum"]
    html = BeautifulSoup(lineup_html(view), "html.parser")
    assert "103" in html.select_one(".col-maximum[data-label]").text
    assert "★" in html.select_one(".col-run_latest[data-label]").text
    assert horse == before


def test_verified_independent_ai_points_and_rank_use_same_cell():
    _, _, info, view = field("jra", 3)
    for i, horse in enumerate(view, 1):
        score = (.486, .423, .312)[i-1]
        horse["unified_sabcd"] = dict(grade="B", rank=i, retro=False)
        horse["independent_ai_sabcd"] = dict(grade="B", rank=i, score=score,
            source_model_id="independent_ai_v3_20261012_beta1",
            version="independent-ai-sabcd-shadow-20261120-v1")
    before = deepcopy(view)
    doc = BeautifulSoup(lineup_html(view), "html.parser")
    assert [x.text for x in doc.select(".independent-ai-points")] == ["48.6", "42.3", "31.2"]
    assert [x.text for x in doc.select(".independent-ai-position")] == ["(1位)", "(2位)", "(3位)"]
    assert not doc.select_one('#lineup-sort option[value="research_sabcd"]')
    assert not doc.select(".col-research_sabcd, .independent-ai-grade-row")
    for cell, score_rank in zip(doc.select("td.col-evidence_ai_points"), ["48.6(1位)", "42.3(2位)", "31.2(3位)"]):
        assert cell.get_text(strip=True) == score_rank
    assert view == before


def test_phone_header_uses_native_sticky_without_host_scroll_translation():
    from pathlib import Path
    assets = Path(__file__).resolve().parents[1] / "core" / "game_ui_assets"
    js = (assets / "race_comparison.js").read_text(encoding="utf-8")
    css = (assets / "race_comparison.css").read_text(encoding="utf-8")
    phone = js.split("if (window.matchMedia('(max-width:700px)').matches) {", 1)[1].split("let inset = 0;", 1)[0]
    assert "setProperty('--lineup-header-top', '0px')" in phone
    assert "hostWindow.innerHeight" in phone and "return;" in phone
    assert "getBoundingClientRect" not in phone and "visualViewport" not in phone
    assert "addEventListener('scroll', scheduleHostScroll" in js
    assert "if (!window.matchMedia('(max-width:700px)').matches) scheduleHeader();" in js
    assert ".explorer-table thead th{top:0!important}" in css
    assert "86svh" in css


@pytest.mark.parametrize("mode", ["jra", "nar"])
def test_basic_default_keeps_all_horses_and_detailed_data(mode):
    _, _, info, view = field(mode, 12)
    original = deepcopy(view)
    doc = BeautifulSoup(document(view, info["race_id"]), "html.parser")
    lineup = doc.select_one("#lineup-workspace")
    assert lineup.select_one("#lineup-view-basic").has_attr("checked")
    assert not lineup.select_one("#lineup-view-all").has_attr("checked")
    assert "--basic-width:" in lineup.select_one(".explorer-table")["style"]
    assert "--basic-mobile-width:" in lineup.select_one(".explorer-table")["style"]
    assert len(lineup.select("tr[data-horse]")) == 12
    assert len(lineup.select("td.col-ability")) == 12
    assert len(lineup.select("td.col-evidence_ai_points")) == 12
    assert lineup.select_one("th.col-run_latest")
    assert lineup.select_one("th.col-record_venue_distance")
    assert lineup.select_one("#lineup-sort option[value='evidence_base_mix']")
    assert doc.select_one("#additional-evidence") and not doc.select_one("#additional-evidence").has_attr("open")
    assert original == view

def test_ability_gauge_uses_one_score_source_for_entire_race():
    from core.race_explorer_ui import ability_gauges
    cells = {str(i): {"ability": 50+i, "evidence_base_mix": 10*i}
             for i in range(1,5)}
    before = deepcopy(cells)
    source, gauge = ability_gauges(cells)
    assert source == "基本複合（参考）"
    assert "width:25.00%" in gauge["1"] and "10.0" in gauge["1"]
    assert "width:100.00%" in gauge["4"] and "40.0" in gauge["4"]
    assert "位" not in gauge["1"] and "位" not in gauge["4"]
    assert cells == before
    cells["3"]["evidence_base_mix"] = None
    source, gauge = ability_gauges(cells)
    assert source == "純能力"
    assert all(str(50+i)+".0" in gauge[str(i)] for i in range(1,5))
    assert all("基本複合" not in h for h in gauge.values())


def test_ability_gauge_missing_ties_negative_and_withdrawal():
    from core.race_explorer_ui import ability_gauges
    cells = {"1":{"ability":-10}, "2":{"ability":10}, "3":{"ability":None},
             "4":{"ability":999,"withdrawn":True}, "5":{"ability":float("nan")}}
    source, gauge = ability_gauges(cells)
    assert source == "純能力"
    assert "width:0.00%" in gauge["1"] and "-10.0" in gauge["1"]
    assert "width:100.00%" in gauge["2"]
    assert "未取得" in gauge["3"] and "未取得" in gauge["5"]
    assert "取消・除外" in gauge["4"] and "999" not in gauge["4"]
    _, tied = ability_gauges({"1":{"ability":5}, "2":{"ability":5}})
    assert all("width:50.00%" in h for h in tied.values())
    _, single = ability_gauges({"1":{"ability":5}, "2":{"ability":None}})
    assert "5.0" in single["1"] and "horse-gauge-track" not in single["1"]


@pytest.mark.parametrize("mode", ["jra", "nar"])
def test_name_gauge_no_rank_keeps_manual_selection(mode):
    _, _, info, view = field(mode, 12)
    before = deepcopy(view)
    doc = BeautifulSoup(document(view, info["race_id"]), "html.parser")
    lineup = doc.select_one("#lineup-workspace")
    assert lineup.select_one(".horse-gauge-legend")
    assert len(lineup.select("td.col-name .horse-gauge")) == 12
    assert len(lineup.select("td.col-name .horse-name-age + .horse-gauge")) == 12
    assert len(lineup.select("input[data-user-check]")) == 12
    for gauge in lineup.select("td.col-name .horse-gauge"):
        assert "位" not in gauge.get_text() and "%" not in gauge.get_text()
    assert view == before


@pytest.mark.parametrize("mode", ["jra", "nar"])
def test_no_strength_badges_in_lineup(mode):
    _, _, info, view = field(mode, 6)
    before = deepcopy(view)
    doc = BeautifulSoup(document(view, info["race_id"]), "html.parser")
    rows = doc.select("#lineup-workspace .explorer-table tbody tr[data-horse]")
    assert len(rows) == len(view)
    assert not doc.select(".runner-strengths, .runner-strength-key, .runner-strengths-pair")
    assert view == before


def test_regional_lineup_without_central_module(monkeypatch):
    import sys
    _, _, info, view = field("nar", 11)
    monkeypatch.setitem(sys.modules, "core.runner_strengths", None)
    doc = BeautifulSoup(document(view, info["race_id"]), "html.parser")
    assert len(doc.select("#lineup-workspace .explorer-table tbody tr[data-horse]")) == 11
    assert not doc.select(".runner-strengths")
