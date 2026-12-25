"""Normal A comparison workspace: typed table cells and browser-only controls."""
import json

from .prediction_table_ui import number
from .final_candidate_selection import formal_score
from .race_explorer_common import comparison_index_html, number_badge, plain, value
from .race_explorer_cards import detail_html, pickup_html
from .race_explorer_columns import columns, records
from .prestart_display import win_line, win_legend, review_html, KEY as WIN_REFERENCE_KEY
from .class_margin_comparison import panel_html as class_margin_html
from .course_evidence_comparison import course_html, live_projection, evidence_cell, evidence_tabs, horse_evidence_html
from .race_explorer_visuals import ability_html, development_html, ai_score_html
from .unified_input_audit import unified_input_audit_html
from .unified_no_class_trial import trial_html as unified_no_class_trial_html


def ability_gauges(cells):
    """Presentation only. One existing score source and scale per race."""
    from .course_basic_reference import number as finite_number

    active = {no: row for no, row in cells.items() if not row.get("withdrawn")}
    composite = {no: finite_number(row.get("evidence_base_mix")) for no, row in active.items()}
    use_composite = len(active) >= 4 and all(
        v is not None and 0 <= v <= 100 for v in composite.values())
    source = "基本複合（参考）" if use_composite else "純能力"
    scores = composite if use_composite else {
        no: finite_number(row.get("ability")) for no, row in active.items()}
    known = [v for v in scores.values() if v is not None]
    low, high = (min(0.0, min(known)), max(known)) if known else (0.0, 0.0)
    same = bool(known) and min(known) == max(known)
    result = {}
    for no, row in cells.items():
        v = scores.get(no)
        if row.get("withdrawn"):
            result[no] = '<span class="horse-gauge horse-gauge-missing">取消・除外</span>'
        elif v is None:
            result[no] = '<span class="horse-gauge horse-gauge-missing">未取得</span>'
        else:
            label = source + " " + f"{v:.1f}" + "（同一レース内の参考値・確率ではありません）"
            bar = ''
            if len(known) >= 2:
                width = 50.0 if same else max(0.0, min(100.0, (v-low)/(high-low)*100))
                bar = ('<span class="horse-gauge-track" aria-hidden="true">'
                       + f'<span class="horse-gauge-fill" style="width:{width:.2f}%"></span></span>')
            result[no] = ('<span class="horse-gauge" title="'+plain(label)+'">'
                          + bar + '<span class="horse-gauge-value">'+f"{v:.1f}"+'</span></span>')
    return source, result


def _cell(horse, cells, key):
    if key.startswith('evidence_'):
        return evidence_cell(cells, key)
    item = cells.get(key)
    if key == 'user':
        return '<label class="user-check-target"><input type="checkbox" class="user-horse-check" data-user-check="'+plain(horse.get('no'))+'" aria-label="自分のチェック '+plain(horse.get('no'))+' '+plain(horse.get('name'))+'"></label>'
    if key == 'no':
        return number_badge(horse)
    if key == 'name':
        no = plain(horse.get('no'))
        return '<button type="button" class="horse-select" data-horse-open="'+no+'" aria-expanded="false" aria-controls="horse-detail-'+no+'"><span class="horse-name-age"><strong>'+value(item)+'</strong><span class="horse-age" title="性齢">'+value(cells.get('age'), '―')+'</span></span>'+cells.get('_ability_gauge_html','')+win_line(horse, bool(cells.get('withdrawn')) )+'</button>'
    if key in ('score', 'ability', 'distance', 'course', 'star', 'away'):
        rank_key = 'rank' if key == 'score' else key + '_rank'
        return comparison_index_html(item, cells.get(rank_key))
    if key in ('average', 'maximum', 'reference_score'):
        return comparison_index_html(item, ranked=False)
    if key == 'research_sabcd':
        score = cells.get('independent_ai_sabcd_score')
        rank = cells.get('independent_ai_rank')
        if item not in ('S', 'A', 'B', 'C', 'D') or score is None or rank is None:
            return '<span class="missing-cell">未取得</span>'
        return ('<span class="comparison-metric independent-ai-evaluation"'
                ' title="今回の3着以内参考モデル値×100（未校正、確率ではありません）">'
                '<span class="independent-ai-grade-row"><span class="independent-sabcd independent-sabcd-'+plain(item)+'">'+value(item)+'</span></span>'
                '<span class="independent-ai-score-row"><b class="independent-ai-points">'+f'{score*100:.1f}'+'</b>'
                '<span class="independent-ai-position" style="margin-left:3px">('+str(rank)+'位)</span></span></span>')
    if key == 'nar_form_rank':
        return '<b class="metric-number">'+value(item)+'位</b>' if item is not None else '<span class="missing-cell">未取得</span>'
    if key == 'style':
        # Four squares show saved running style, not a computed race grade.
        saved = str(item or '').strip()
        style_key = next((prefix for prefix in ('逃', '先', '差', '追')
                          if saved.startswith(prefix)), None)
        descriptions = {'逃': '逃げ', '先': '先行', '差': '差し', '追': '追込'}
        squares = ''.join(
            '<span class="running-style-square'+(
                ' running-style-square-active' if prefix == style_key else ''
            )+'" title="'+plain(descriptions[prefix])+'">'+prefix+'</span>'
            for prefix in ('逃', '先', '差', '追')
        )
        start, corner = cells.get('start_rank'), cells.get('corner')
        positions = ('序盤'+(value(start) if start is not None else '—')
                     +' / 4角'+(value(corner) if corner is not None else '—'))
        title = ('保存脚質：'+(saved if style_key else '未取得')
                 +'｜序盤予測：'+(str(start) if start is not None else '未取得')
                 +'｜4角予測：'+(str(corner) if corner is not None else '未取得'))
        return ('<span class="running-style-cell" title="'+plain(title)+'">'
                '<span class="running-style-squares" aria-label="保存脚質 '+plain(
                    descriptions.get(style_key, '未取得'))+'">'+squares+'</span>'
                '<small class="running-style-position">'+positions+'</small></span>')
    if key == 'corner':
        return value(item)+'番手' if item is not None else '<span class="missing-cell">未取得</span>'
    if key in ('run_old','run_middle','run_latest'):
        star = ' <span class="maximum-match" title="保存された最高指数と一致">★</span>' if cells.get(key+'_is_maximum') else ''
        note = cells.get(key+'_note')
        cls = cells.get(key+'_class')
        source = cells.get(key+'_class_source')
        title = ' title="'+plain(source)+'"' if source else ''
        history_line = ('<small class="run-finish-class"><span class="run-finish">着順 '+value(cells.get(key+'_finish'))+'</span> '
                        '<span class="run-class"'+title+'>クラス '+value(cls)+'</span></small>')
        # Only dated, horse-matched pre-race Data24 text; AI-generated text
        # must not be mistaken for a newspaper short review.
        note_html = ('<small class="run-short-review">短評：'+value(note)+'</small>') if note else ''
        return ('<b class="metric-number">'+value(item)+star+'</b>'+history_line+
                '<small class="run-condition">'+value(cells.get(key+'_condition'))+'</small>'
                '<small>'+value(cells.get(key+'_date'))+'</small>'+note_html)
    if key == 'jockey':
        rate, n = cells.get('jockey_place_rate'), cells.get('jockey_sample_size')
        stats = ('複勝率 '+value(rate)+'%（'+value(n)+'走）'
                 if rate is not None and n else ('複勝率未取得（0走）' if n == 0 else '複勝率・走数未取得'))
        previous, current = cells.get('previous_jockey'), item
        change = cells.get('jockey_change') or ''
        if previous and current and previous != current:
            change = previous+' → '+current
        return ('<span class="comparison-snippet" title="'+plain(cells.get('jockey_stat_condition') or '対象条件未取得')+'"><strong>'+value(item)+'</strong>'
                '<small>'+stats+'</small><small>'+value(change)+'</small></span>')
    if key == 'odds':
        return '<b class="metric-number">'+value(item)+'倍</b>' if item is not None else '<span class="missing-cell">'+('取消・除外' if cells.get('withdrawn') is True else '未取得')+'</span>'
    if key == 'popularity':
        return value(item)+'番人気' if item is not None else '<span class="missing-cell">未取得</span>'
    if key == 'rest_days':
        return value(cells.get('rest_label'))+('<small>'+value(item)+'日</small>' if item is not None else '')
    if key == 'weight':
        return value(item)+'kg' if item is not None else '<span class="missing-cell">未取得</span>'
    if key == 'weight_delta':
        return value(cells.get('weight_delta_label'))
    if key.startswith('record_') or key == 'materials':
        return '<span class="comparison-snippet">'+value(item)+'</span>'
    if item is None:
        return '<span class="missing-cell">未取得</span>'
    if isinstance(item, (int, float)):
        return '<b class="metric-number">'+value(item)+'</b>'
    return value(item)


def _options(schema, first=None):
    # The sort menu is deliberately compact; all other visible columns
    # remain sortable through their headers, and filters remain unchanged.
    priority = (first, 'e_rank', 'ability', 'ability_rank', 'evidence_formal_rank', 'evidence_ai_points', 'evidence_base_mix', 'corner', 'evidence_late_count', 'evidence_clock') if first else ()
    ordered = [spec for key in priority for spec in schema if spec['key'] == key] if first else schema
    return ''.join('<option value="'+plain(spec['key'])+'">'+plain('SABCD順' if first and spec['key'] == 'research_sabcd' else spec['label'])+'</option>' for spec in ordered)


def lineup_html(view):
    # Final presentation boundary: preserve the last full-field overlay.
    from .race_condition_index_display import restore_display_indices
    view = restore_display_indices(view)
    schema, cells = live_projection(view, columns(view), records(view))
    if any(row.get("withdrawn") for row in cells.values()):
        view = [dict(h, **{WIN_REFERENCE_KEY: None}) if WIN_REFERENCE_KEY in h else h for h in view]
    shown_schema = [spec for spec in schema if not spec.get('table_hidden')]
    widths = dict(user=42, frame=36, no=44, name=190, jockey=160, score=120, nar_form_rank=115, research_sabcd=108, frozen_review=128, career_course=142,
                  rank=70, popularity=70, style=102, corner=70, training=60,
                  run_old=134, run_middle=134, run_latest=134, jockey_change=160,
                  record_venue=190, record_distance=190, record_venue_distance=190, materials=220)
    mobile_widths = dict(user=28, frame=22, no=30, name=100, jockey=132,
                         score=100, reference_score=110, nar_form_rank=93, research_sabcd=66, frozen_review=104, career_course=112, popularity=56, style=94,
                         corner=62, training=48, run_old=108, run_middle=108,
                         run_latest=108, jockey_change=128, record_venue=156,
                         record_distance=156, record_venue_distance=156, materials=176)
    widths['reference_score'] = 120
    # Evaluation columns stay in the DOM and sort/filter schema, but start hidden.
    evaluation_keys = frozenset(('ability', 'evidence_ai_points', 'evidence_formal_rank', 'evidence_base_mix'))
    evaluation_width = sum(widths.get(spec['key'], 88) for spec in shown_schema if spec['key'] in evaluation_keys)
    evaluation_mobile_width = sum(mobile_widths.get(spec['key'], 72) for spec in shown_schema if spec['key'] in evaluation_keys)
    table_width = sum(widths.get(spec['key'], 88) for spec in shown_schema)
    mobile_width = sum(mobile_widths.get(spec['key'], 72) for spec in shown_schema)
    # Compact view is presentation only; keep all columns and their sort/filter data.
    gauge_source, gauge_html = ability_gauges(cells)
    if view and view[0].get("e_rank"):
        gauge_html = {str(h["no"]): f'<strong style="display:block">AI {int(h["e_rank"])}番手</strong>' for h in view}
        gauge_source = "中央E方式のAI評価順"
    basic_keys = frozenset(("user", "frame", "no", "name", "odds", "jockey", "style", "corner", "run_latest", "record_venue_distance"))
    basic_width = sum(widths.get(spec['key'], 88) for spec in shown_schema if spec['key'] in basic_keys)
    basic_mobile_width = sum(mobile_widths.get(spec['key'], 72) for spec in shown_schema if spec['key'] in basic_keys)
    # Never require the JRA-only notice module for a regional field.
    central_note = ""
    if view and view[0].get("mode") == "jra":
        try:
            from .runner_strengths import notice
            central_note = notice(view)
        except (ImportError, AttributeError, KeyError, TypeError, ValueError):
            central_note = '<p class="help">中央の本命候補の案内を表示できません。</p>'
    headers = []
    for spec in shown_schema:
        key, label = spec['key'], spec['label']
        cls = 'col-'+key+(' col-number' if key == 'no' else '')
        headers.append('<th scope="col" class="'+cls+'" data-column="'+key+'" aria-sort="none"><button type="button" class="column-sort" data-column-sort="'+key+'" aria-label="'+plain(label)+'で並び替え"><span class="column-label">'+plain(label)+'</span></button><button type="button" class="column-filter" data-column-filter="'+key+'" aria-label="'+plain(label)+'で絞り込む" title="'+plain(label)+'で絞り込む"></button></th>')
    rows = []
    for horse in sorted(view, key=lambda h: (number(h.get('no')) is None, number(h.get('no')) or 0)):
        no = str(horse.get('no', ''))
        row = dict(cells[no], _ability_gauge_html=gauge_html[no])
        content = []
        for spec in shown_schema:
            key = spec['key']
            cls = 'col-'+key+(' col-number' if key == 'no' else '')
            tooltip = ('保存済み発走前の独立AI参考3着内モデル値（確率として未校正）'
                       if key == 'research_sabcd' and row.get(key) else
                       str(row.get(key) if row.get(key) is not None else '未取得'))
            body = _cell(horse, row, key)
            content.append('<td class="'+cls+'" data-label="'+plain(spec['label'])+'" title="'+plain(tooltip)+'">'+body+'</td>')
        rows.append('<tr data-row="'+plain(no)+'" data-horse="'+plain(no)+'">'+''.join(content)+'</tr>')
    nar_help = ('<p class="help">NAR前走参考順位は過去走・4角による研究用の全頭参考順位。'
                '純能力・購入判断は変更しません。回収率改善は未検証です。</p>'
                if view and view[0].get("mode") == "nar" else '')
    independent_help = ('<p class="help">独立AI評価は今回の出走メンバー・条件での3着以内参考モデル値を100倍して点数表示。'
                        '点数のみ小数第1位に丸めます。'
                        '未校正で実測確率ではありません。未取得は旧評価で代用しません。正式順位・純能力・印・買い目は不変。</p>')
    return ('<section class="lineup-workspace" id="lineup-workspace"><div class="explorer-section-heading"><div><span class="eyebrow">COMPARE ALL RUNNERS</span><h2>全頭比較 ― 項目別実績</h2></div><span class="count">全'+str(len(view))+'頭</span></div>'
            '<p class="help">自分の✓は何頭でも選べます。予測・保存・買い目には反映しません。列見出しで並び替え、馬名から詳細を開けます。</p>'
            +nar_help+independent_help+win_legend(view)+review_html(view, basis="independent")+
            '<div class="lineup-toolbar"><label>表示 <select id="lineup-filter"><option value="all">全頭表示</option><option value="selected">自分の✓だけ表示</option></select></label>'
            '<label>並び順 <select id="lineup-sort">'+_options(schema, 'no')+'</select></label>'
            '<label>方向 <select id="lineup-direction"><option value="asc">昇順</option><option value="desc">降順</option></select></label>'
            '<label class="lineup-evaluation-toggle"><input type="checkbox" id="lineup-evaluation-visible">追加評価値を表示</label>'
            '<button type="button" id="clear-user-selection">選択クリア</button><span id="selection-count" role="status" aria-live="polite">自分の✓ 0頭</span></div>'
            '<fieldset class="lineup-view-tabs"><legend>比較項目</legend>'
            '<label><input type="radio" name="lineup-view" id="lineup-view-basic" value="basic" checked><span>基本</span></label>'
            '<label><input type="radio" name="lineup-view" id="lineup-view-all" value="all"><span>全項目</span></label>'
            '</fieldset>'
            '<details class="column-filters" id="lineup-filters" data-persist-panel><summary>列で絞り込む <span id="filter-count">条件なし</span></summary><div class="column-filter-editor">'
            '<label>対象列 <select id="filter-column">'+_options(schema)+'</select></label>'
            '<label>取得状況 <select id="filter-presence"><option value="all">すべて</option><option value="known">取得済み</option><option value="missing">未取得のみ</option></select></label>'
            '<div id="filter-number-fields"><label>下限 <input id="filter-min" type="number" step="any" inputmode="decimal"></label><label>上限 <input id="filter-max" type="number" step="any" inputmode="decimal"></label></div>'
            '<label id="filter-text-fields">含む文字・開催条件 <input id="filter-text" type="search"></label>'
            '<label id="filter-choice-field">値 <select id="filter-choice"></select></label>'
            '<button type="button" id="add-column-filter">この条件を適用</button><button type="button" id="clear-column-filters">絞り込み全解除</button></div><p id="column-filter-error" role="status" aria-live="polite"></p>'
            '<p class="help">複数の列を組み合わせられます。間隔は日数、過去走は指数範囲と開催条件で指定できます。未取得は並び順にかかわらず末尾です。</p></details>'
            '<div id="active-column-filters" aria-label="適用中の絞り込み"></div>'
            '<p class="horse-gauge-legend">馬名下：<strong>'+plain(gauge_source)+'</strong>（全頭共通尺度・確率ではありません）</p>'
            +central_note+
            '<p id="lineup-empty" class="no-data" hidden>条件に合う馬がいません。絞り込みを解除するか、全頭表示に切り替えてください。</p>'
            '<div class="table-scroll explorer-table-scroll" tabindex="0" aria-label="全頭比較・縦横スクロール"><table class="explorer-table" style="--comparison-width:'+str(table_width)+'px;--comparison-mobile-width:'+str(mobile_width)+'px;--evaluation-width:'+str(evaluation_width)+'px;--evaluation-mobile-width:'+str(evaluation_mobile_width)+'px;--basic-width:'+str(basic_width)+'px;--basic-mobile-width:'+str(basic_mobile_width)+'px"><thead><tr>'+''.join(headers)+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div>'
            '<p class="help">下段は各指数の順位です。上位3位の記号は各指数の順位表示で、総合評価や印ではありません。過去走は3走前 → 2走前 → 前走。★は保存された最高指数との一致です。</p></section>')


def _accordion(panel_id, title, description, body):
    return '<details class="overview-accordion" id="'+panel_id+'" data-persist-panel><summary><span class="overview-title">'+title+'</span><span class="overview-description">'+description+'</span></summary><div class="overview-body">'+body+'</div></details>'


def document(view, race_key='', paper_decision=None, portable=None):
    from .game_race_ui import ASSETS, comparison_data, comparison_html, nar_watch_html, paper_html, odds_status
    from .race_condition_index_display import restore_display_indices
    from .race_explorer_trial_audit import race_html as trial_race_html
    view = restore_display_indices(view)
    context = view[0].get('race_context', {}) if view else {}
    schema, cells = live_projection(view, columns(view), records(view))
    horses = []
    for horse in view:
        sort = dict(horse.get('sort_values') or {})
        sort['score'] = sort['final_score'] = formal_score(horse)
        horses.append(dict(no=horse['no'], rank=cells[str(horse['no'])]['rank'], sort=sort, values=cells[str(horse['no'])]))
    payload = dict(experience='race-comparison', active_model='A', race_key=race_key, columns=schema, horses=horses,
                   names=[str(h['no'])+' '+str(h['name']) for h in view], cards=[detail_html(h) for h in view],
                   tabs=comparison_data(view, view[0].get('mode', 'jra') if view else 'jra', race_key, portable))
    data = json.dumps(payload, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    css = ''.join((ASSETS/name).read_text(encoding='utf-8') for name in ('race.css', 'race_cards.css', 'race_comparison.css'))
    script = '\n'.join((ASSETS/name).read_text(encoding='utf-8') for name in ('race_comparison.js', 'race.js'))
    return ('<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>'+css+'</style><body class="race-explorer"><main>'
            +course_html(view, cells)
            +odds_status(view)+lineup_html(view)
            +'<details class="basic-detail-panel" id="additional-evidence"><summary>追加の実績・展開資料（参考）</summary>'
            +class_margin_html(view,cells)+evidence_tabs(view,cells)+'</details>'
            +_accordion('race-development', 'レース展開予想', '保存されたペース・脚質・4角想定を確認できます。', development_html(view, context).replace('レース展開予測', 'レース展開予想'))
            +_accordion('race-ability', 'AI評価の見える化', '点数の差を共通尺度で確認できます。', unified_no_class_trial_html(view)+'<details class="detail-input-quality"><summary>現行独立AI点（参考）</summary>'+ai_score_html(view, cells)+'</details>'+unified_input_audit_html(view)+'<details class="detail-input-quality"><summary>純能力の見える化（参考）</summary>'+ability_html(view)+'</details>'+'<details class="detail-input-quality" data-experimental="race-audit-panel"><summary>試験表示：展開注意・能力拮抗度</summary>'+trial_race_html(view, context)+'</details>')

            +'<details class="detail-analysis" id="detail-analysis" data-persist-panel><summary>詳細分析・研究機能 <span>独立指標10項目</span></summary>'+comparison_html(view, view[0].get('mode', 'jra') if view else 'jra')+'</details>'
            +'<details class="advanced-research" id="saved-research" data-persist-panel><summary>買い目・保存済み研究情報</summary>'+nar_watch_html(view, portable)+paper_html(view, race_key, paper_decision)+'</details>'
            +'<section id="selected-section" hidden><div id="selected-card"></div></section><p id="selection-status" class="sr-only" role="status" aria-live="polite"></p>'
            +'<noscript>比較する馬の選択や詳細表示にはJavaScriptを有効にしてください。</noscript></main><script type="application/json" id="race-data">'+data+'</script><script>'+script+'</script></body></html>')
