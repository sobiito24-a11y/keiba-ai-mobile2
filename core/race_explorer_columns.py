"""Typed, read-only cells for the normal all-runner comparison table.

The browser may sort and filter these values, but they are never prediction
inputs.  In particular ranks are saved ranks, prices come from the existing
race-wide odds overlay, and absent values remain JSON null rather than zero.
"""
from collections.abc import Mapping
from math import isfinite
import re

from .final_candidate_selection import formal_score
from .race_condition_index_display import condition_cell, display_facts
from .race_explorer_common import material_text


_MISSING = frozenset(("", "—", "―", "－", "-", "未取得", "不明", "対象外",
                      "データなし", "未計算", "none", "nan", "nat", "<na>",
                      "inf", "+inf", "-inf", "infinity", "+infinity", "-infinity"))
_RUNS = (("run_old", "3走前"), ("run_middle", "2走前"), ("run_latest", "前走"))


def _mapping(item):
    return item if isinstance(item, Mapping) else {}


def _number(item):
    if isinstance(item, bool):
        return None
    try:
        result = float(item)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if isfinite(result) else None


def _integer(item, minimum=1, maximum=None):
    result = _number(item)
    if result is None or not result.is_integer() or result < minimum:
        return None
    return int(result) if maximum is None or result <= maximum else None


def _text(item):
    if item is None or isinstance(item, (bool, Mapping, list, tuple, set)):
        return None
    result = str(item).strip()
    return None if result.casefold() in _MISSING else result


def _past_finish(value):
    """Only accept an explicit finishing position or official status."""
    label = _text(value)
    if label is None:
        return None
    match = re.fullmatch(r"([1-9]\d?)(?:\.0)?(?:着)?", label)
    if match:
        return str(int(match.group(1))) + "着"
    if label in ("中止", "競走中止", "失格", "取消", "除外", "降着"):
        return label
    return None


def _material(item):
    values = item if isinstance(item, (list, tuple)) else (item,)
    result = [clean for value in values
              if (raw := _text(value)) and (clean := _text(material_text(raw)))]
    return " / ".join(result) or None


def _spec(key, label, kind, **extra):
    return dict(key=key, label=label, type=kind, **extra)


def columns(view):
    """Return the comparison schema, with training present only for JRA.

    Paired ranks remain independently sortable/filterable but share the value
    cell in the table rather than consuming another horizontal column.

    A numeric historical-index column also has a ``text_key`` pointing to its
    saved condition/date text.  This permits condition searches without
    converting the numeric sort or index range into a lexical comparison.
    """
    jra = bool(view and _mapping(view[0]).get("mode") == "jra")
    result = [
        _spec("user", "自分の✓", "boolean"),
        _spec("frame", "枠番", "number"), _spec("no", "馬番", "number"),
        _spec("name", "馬名・性齢", "text"), _spec("age", "性齢", "text", table_hidden=True),
        _spec("jockey", "騎手・複勝率", "text"), _spec("odds", "単勝", "number"),
        _spec("jockey_place_rate", "騎手複勝率", "number", table_hidden=True),
        _spec("jockey_sample_size", "騎手対象走数", "number", table_hidden=True),
        _spec("popularity", "人気", "rank"),
        _spec("research_sabcd", "独立AI/ランク", "grade", options=["S", "A", "B", "C", "D"]),
        _spec("ability", "純能力指数", "number", rank_key="ability_rank"),
        _spec("ability_rank", "純能力順位", "rank", table_hidden=True),
        _spec("distance", "距離指数", "number", rank_key="distance_rank"),
        _spec("distance_rank", "距離順位", "rank", table_hidden=True),
        _spec("course", "コース指数", "number", rank_key="course_rank"),
        _spec("course_rank", "コース順位", "rank", table_hidden=True),
    ]
    # Evidence-only prospective research label; no final score or mark.
    position = next(i for i, spec in enumerate(result) if spec["key"] == "ability_rank") + 1
    result.insert(position, _spec(
        "frozen_review", "JRA相手比較" if jra else "NAR見直し", "text",
    ))
    result.append(_spec("frozen_review_reason", "研究チェック根拠", "text", table_hidden=True))
    # Keep only one S/A/B/C/D in the main view; saved grades are never
    # re-derived from odds, post-race data, formal marks or model B.
    result.extend((
        _spec("unified_sabcd_rank", "統合研究順位（比較用）", "rank", table_hidden=True),
        _spec("independent_ai_rank", "独立AI順", "rank", table_hidden=True),
        _spec("independent_ai_sabcd_score", "独立AI3着内参考値（未校正）", "number", table_hidden=True),
    ))
    if jra:
        # All-career course records are only shown when an actual saved
        # newspaper Performance row matches the current course exactly.
        insert_at = next(i for i, spec in enumerate(result) if spec["key"] == "course_rank") + 1
        result.insert(insert_at, _spec("career_course", "同コース全戦績", "text"))
    if not jra:
        # New research-only column next to pure ability. No formal rank, no marks.
        position = next(i for i, spec in enumerate(result) if spec["key"] == "ability_rank") + 1
        result.insert(position, _spec("nar_form_rank", "NAR前走参考順位", "rank"))
        result.append(_spec("nar_form_reason", "前走参考根拠", "text", table_hidden=True))
        result.append(_spec("nar_form_flag", "前走再確認材料", "text", table_hidden=True))
    for key, label in (("star", "同場同距離指数"), ("away", "別場同距離指数")):
        if any(_number(condition_cell(_mapping(horse), key).get("value")) is not None for horse in view or ()):
            result.extend((_spec(key, label, "number", rank_key=key + "_rank"),
                           _spec(key + "_rank", label + "順位", "rank", table_hidden=True)))
    result.extend([
        *(_spec(key, label, "number", text_key=key + "_condition")
          for key, label in _RUNS),
        _spec("average", "3走平均", "number"),
        _spec("maximum", "★最高指数", "number"),
        _spec("style", "脚質・位置", "text"),
        _spec("corner", "4角想定", "rank"),
        _spec("rest_days", "前走間隔", "number", unit="日"),
    ])
    if jra:
        result.append(_spec("training", "調教", "grade", options=["A", "B", "C", "D"]))
    result.extend((
        _spec("weight", "今回斤量", "number", unit="kg"),
        _spec("weight_delta", "前走比", "number", unit="kg"),
        _spec("jockey_change", "騎手変更", "text"),
        _spec("record_venue", "同競馬場実績", "text"),
        _spec("record_distance", "同距離実績", "text"),
        _spec("record_venue_distance", "同競馬場・同距離実績", "text"),
        _spec("materials", "判断材料", "text"),
    ))
    # Prefer facts; keep existing fields available, with the AI grade last.
    first = ("user", "frame", "no", "name", "odds", "popularity", "ability", "jockey")
    indexed = {spec["key"]: spec for spec in result}
    return [indexed[k] for k in first] + [
        spec for spec in result if spec["key"] not in (*first, "research_sabcd")
    ] + [indexed["research_sabcd"]]


def _metric(horse, metrics, key):
    """Read the existing metric cell; an explicit missing cell stays missing."""
    cell = _mapping(metrics.get(key)) if key in metrics else _mapping(horse.get(key))
    if key == "ability" and key not in metrics:
        cell = dict(value=horse.get("ability"), rank=horse.get("ability_rank"))
    index = _number(cell.get("value"))
    return index, _integer(cell.get("rank")) if index is not None else None


def _a_values(horse):
    # The normal route receives A.  If a research projection is accidentally
    # passed here, copied B scores must not become the A column values.
    if horse.get("active_model") == "B":
        model_a = _mapping(horse.get("model_a"))
        score = (_number(horse.get("candidate_formal_score"))
                 if "candidate_formal_score" in horse else _number(model_a.get("score")))
        rank = _integer(model_a.get("rank"))
        return score, None if horse.get("mode") == "nar" and score is None else rank
    try:
        score = _number(formal_score(horse))
    except (TypeError, ValueError, OverflowError):
        score = None
    rank = _integer(horse.get("rank"))
    # NAR may retain a reference display rank below Top5. It does not attest to
    # a formal score/rank, and must never be shown as such in the normal UI.
    return score, None if horse.get("mode") == "nar" and score is None else rank


def _reference_score(horse):
    saved = _mapping(horse.get("reference_score"))
    return _number(saved.get("value")) if horse.get("mode") == "nar" and saved.get("kind") == "reference" else None


def _record_text(facts):
    raw = facts.get("condition_records")
    return {item.get("key"): _text(item.get("text")) for item in raw
            if isinstance(item, Mapping) and isinstance(item.get("key"), str)} if isinstance(raw, (list, tuple)) else {}


def _verified_independent(independent, unified, *, maximum=None):
    """Return only the saved, matched independent projection; never legacy values."""
    rank = _integer(independent.get("rank"), maximum=maximum)
    score = _number(independent.get("score"))
    grade = independent.get("grade")
    if (independent.get("source_model_id") != "independent_ai_v3_20261012_beta1"
            or independent.get("version") != "independent-ai-sabcd-shadow-20261120-v1"
            or grade not in ("S", "A", "B", "C", "D")
            or grade != unified.get("grade") or rank is None
            or rank != _integer(unified.get("rank"))
            or unified.get("retro") is not False
            or score is None or not 0 <= score <= 1):
        return None, None, None
    return grade, rank, score


def records(view, *, detail=False):
    """Return horse-number keyed JSON scalar cells without changing the view.

    ``user`` is deliberately false for every row.  The browser replaces that
    one cell with its separate manual-selection set.  No AI membership/mark is
    serialized here and no rank is calculated from scores or odds.
    """
    result = {}
    for raw in view or ():
        horse = _mapping(raw)
        no = str(horse.get("no", ""))
        facts = display_facts(horse)
        metrics = _mapping(facts.get("metrics")) or _mapping(horse.get("final_metrics"))
        sort = _mapping(horse.get("sort_values"))
        prices = _number(sort.get("odds") if "odds" in sort else horse.get("odds"))
        # Partial batches and withdrawals have explicit null overlay cells;
        # never revive an older raw horse price or a guessed popularity rank.
        odds = prices if prices is not None and prices > 0 else None
        popularity = _integer(sort.get("popularity") if "popularity" in sort else horse.get("popularity"))
        score, rank = _a_values(horse)
        ability, ability_rank = _metric(horse, metrics, "ability")
        distance, distance_rank = _metric(horse, metrics, "distance")
        course, course_rank = _metric(horse, metrics, "course")
        star, star_rank = _metric(horse, {"star": condition_cell(horse, "star")}, "star")
        away, away_rank = _metric(horse, {"away": condition_cell(horse, "away")}, "away")
        condition = _record_text(facts)
        plus, caution = _material(facts.get("plus")), _material(facts.get("caution"))
        materials = " / ".join(label + text for label, text in (
            ("プラス：", plus), ("注意：", caution)) if text) or None
        grade = _text(facts.get("training"))
        grade = grade if grade in ("A", "B", "C", "D") and horse.get("mode") == "jra" else None
        current_weight = _number(facts.get("current_weight"))
        independent = _mapping(horse.get("independent_ai_sabcd"))
        unified = _mapping(horse.get("unified_sabcd"))
        display_grade, ai_rank, ai_score = _verified_independent(
            independent, unified, maximum=None if detail else len(view))
        jockey_audit = _mapping(_mapping(_mapping(horse.get("candidate_evidence")).get("audit")).get("jockey"))
        jockey_name = _text(facts.get("current_jockey", horse.get("jockey")))
        previous_jockey = _text(facts.get("previous_jockey"))
        from .jockey_positive import identity
        matched_jockey = (bool(jockey_name) and identity(jockey_name) ==
                          identity(jockey_audit.get("current_jockey_name")))
        jockey_n = _integer(jockey_audit.get("current_jockey_sample_size"), minimum=0) if matched_jockey else None
        jockey_rate = _number(jockey_audit.get("current_jockey_place_rate")) if matched_jockey else None
        if jockey_n is None or jockey_n == 0 or jockey_rate is None or not 0 <= jockey_rate <= 100:
            jockey_rate = None
        item = dict(
            user=False, frame=_integer(horse.get("frame"), maximum=8),
            no=_integer(horse.get("no")), name=_text(horse.get("name")),
            age=_text(horse.get("age")),
            jockey=jockey_name, previous_jockey=previous_jockey,
            jockey_place_rate=jockey_rate, jockey_sample_size=jockey_n,
            jockey_stat_condition=_text(jockey_audit.get("jockey_stat_condition")) if matched_jockey else None,
            odds=odds, popularity=popularity, score=score, rank=rank,
            research_sabcd=display_grade,
            unified_sabcd_rank=_integer(unified.get("rank")) if display_grade else None,
            independent_ai_rank=ai_rank,
            independent_ai_sabcd_score=ai_score,
            ability=ability, ability_rank=ability_rank,
            nar_form_rank=_integer(horse.get("nar_form_ref_rank")) if horse.get("mode") == "nar" else None,
            nar_form_reason=_text(horse.get("nar_form_ref_reason")) if horse.get("mode") == "nar" else None,
            nar_form_flag=_text(horse.get("nar_form_ref_flag")) if horse.get("mode") == "nar" else None,
            frozen_review=_text(horse.get("frozen_review_label")),
            frozen_review_reason=_text(horse.get("frozen_review_reason")),
            career_course=(
                "-".join(str(int(horse["jra_career_current_course"][key]))
                         for key in ("wins", "seconds", "thirds", "other"))
                if (horse.get("mode") == "jra"
                    and isinstance(horse.get("jra_career_current_course"), Mapping)
                    and all(isinstance(horse["jra_career_current_course"].get(key), int)
                            for key in ("wins", "seconds", "thirds", "other")))
                else None
            ),
            distance=distance, distance_rank=distance_rank,
            course=course, course_rank=course_rank,
            star=star, star_rank=star_rank, away=away, away_rank=away_rank,
            reference_score=_reference_score(horse),
            average=_number(metrics.get("average")), maximum=_number(_mapping(horse.get("condition_index_display")).get("maximum", metrics.get("maximum"))),
            style=_text(metrics.get("style", horse.get("style"))),
            start_rank=_integer(horse.get("start_rank")),
            corner=_integer(metrics.get("corner", horse.get("corner"))),
            rest_days=_integer(facts.get("rest_days"), minimum=0), training=grade,
            weight=current_weight if current_weight is not None and current_weight > 0 else None,
            weight_delta=_number(facts.get("weight_delta")),
            jockey_change=_text(facts.get("jockey_change")),
            record_venue=condition.get("venue"),
            record_distance=condition.get("surface_distance"),
            record_venue_distance=condition.get("venue_distance"), materials=materials,
            rest_label=_text(facts.get("rest_label")),
            weight_label=_text(facts.get("weight_label")),
            weight_delta_label=_text(facts.get("weight_delta_label")),
            plus=plus, caution=caution,
            odds_label=_text(horse.get("odds_label")),
            odds_source=_text(horse.get("odds_source")),
            odds_time=_text(horse.get("odds_time")),
            odds_received_at=_text(horse.get("odds_received_at")),
            withdrawn=isinstance(horse.get("odds"), str) and horse.get("odds") == "取消・除外",
        )
        raw_runs = facts.get("runs")
        if not isinstance(raw_runs, (list, tuple)):
            raw_runs = metrics.get("runs")
        runs = {run.get("label"): run for run in raw_runs if isinstance(run, Mapping)} if isinstance(raw_runs, (list, tuple)) else {}
        notes = _mapping(horse.get("jra_past_short_notes")) if horse.get("mode") == "jra" else {}
        for key, label in _RUNS:
            run = _mapping(runs.get(label))
            item[key + "_note"] = _text(notes.get(label))
            item[key] = _number(run.get("time_index"))
            item[key + "_condition"] = _text(run.get("condition"))
            item[key + "_date"] = _text(run.get("date"))
            from .nar_past_class_display import display_class
            if horse.get("mode") == "nar":
                item[key + "_class"], item[key + "_class_source"] = display_class(run)
            else:
                # Display only explicit saved JRA class tokens; do not infer from indices.
                evidence = " ".join(str(run.get(k) or "") for k in ("class_raw", "race_name", "class_grade_raw"))
                match = re.search(r"(新馬|未勝利|[123１２３]勝クラス|オープン|(?<![A-Za-z0-9])(?:G[123ⅠⅡⅢ]|OP|L)(?![A-Za-z0-9]))", evidence)
                item[key + "_class"] = match.group(0) if match else None
                item[key + "_class_source"] = None
            item[key + "_finish"] = _past_finish(run.get("finish"))

            item[key + "_is_maximum"] = run.get("is_maximum") is True and item[key] is not None
        result[no] = item
    return result
