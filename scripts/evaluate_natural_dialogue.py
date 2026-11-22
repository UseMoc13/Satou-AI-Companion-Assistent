"""S13-D2D3D — optional local Qwen dialogue evaluation.

Usage:
  python -m scripts.evaluate_natural_dialogue
  python -m scripts.evaluate_natural_dialogue --live-local --case project-gentle
  python -m scripts.evaluate_natural_dialogue --live-local --cooldown

Nothing runs against the actual user memory. Every evaluation uses a
TemporaryDirectory; only synthetic messages enter the local Ollama prompt.
"""
import argparse
import sys

from satou.evaluation.natural_dialogue import (
    SCENARIOS, scenario_ids, validate_loopback_url,
    execute_scenario, execute_cooldown_pair, summarize_results,
)

DEFAULT_MODEL = "qwen3.5:4b-q4_K_M"
DEFAULT_URL = "http://127.0.0.1:11434"


def terminal_safe(text):
    """Keep arbitrary model output from emitting terminal control sequences."""
    if type(text) is not str:
        return ""
    return "".join(c if c.isprintable() else " " for c in text)[:900]


def make_parser():
    parser = argparse.ArgumentParser(
        description="Isolated natural Qwen initiative quality evaluation.")
    parser.add_argument(
        "--live-local", action="store_true",
        help="Opt in to sending ONLY synthetic text to local Ollama.")
    parser.add_argument(
        "--case", action="append", choices=scenario_ids(), dest="cases",
        help="Synthetic case to evaluate; repeat to select multiple.")
    parser.add_argument(
        "--cooldown", action="store_true",
        help="Evaluate two replies in one temporary Gentle session.")
    parser.add_argument(
        "--model", default=DEFAULT_MODEL,
        help="Existing installed Ollama model ID (no automatic install).")
    parser.add_argument(
        "--ollama-url", default=DEFAULT_URL,
        help="Only http://127.0.0.1:PORT or http://localhost:PORT.")
    parser.add_argument(
        "--metrics-only", action="store_true",
        help="Hide model-generated text; show heuristic counters only.")
    return parser


def main(argv=None, *, emit=print, run=execute_scenario,
         run_pair=execute_cooldown_pair):
    args = make_parser().parse_args(argv)
    try:
        endpoint = validate_loopback_url(args.ollama_url)
    except ValueError as exc:
        emit(f"[D2D3D] Endpoint ditolak: {exc}")
        return 2
    selected = [s for s in SCENARIOS
                if not args.cases or s.code in set(args.cases)]
    emit("[D2D3D] Evaluasi sintetis terisolasi (tidak memakai memori pengguna).")
    emit(f"[D2D3D] Kasus: {len(selected)}. Model: {args.model}.")
    emit("[D2D3D] Sumber data: kalimat uji hard-coded; database di folder sementara.")
    if not args.live_local:
        for scenario in selected:
            emit(f"  {scenario.code}: {scenario.mode.upper()}, "
                 f"hint yang diharapkan={'ya' if scenario.expected_hint else 'tidak'}")
        if args.cooldown:
            emit("  same-session-cooldown: dua giliran, hanya satu hint.")
        emit("[D2D3D] PLAN ONLY. Tidak ada panggilan Ollama. "
             "Gunakan --live-local untuk menjalankan Qwen nyata.")
        return 0

    results = []
    for scenario in selected:
        emit(f"[D2D3D] Running {scenario.code} ...")
        try:
            item = run(scenario, url=endpoint, model=args.model)
        except Exception as exc:
            # Do not echo raw exception body: local URLs/config may be sensitive.
            emit(f"[D2D3D] ERROR {scenario.code}: {type(exc).__name__}. "
                 "Periksa bahwa model sudah ada dan Ollama lokal aktif.")
            return 1
        if item["hint_offered"] != scenario.expected_hint:
            emit(f"[D2D3D] FAIL {scenario.code}: policy changed.")
            return 1
        results.append(item)
        f = item["flags"]
        emit(f"  hint={'ya' if item['hint_offered'] else 'tidak'}; "
             f"pertanyaan={f['question_marks']}; "
             f"multi-pertanyaan={f['many_questions']}; "
             f"pembuka-template={f['template_opener']}; "
             f"asumsi-suka={f['assumed_liking']}; "
             f"asumsi-sibuk={f['assumed_busy']}; "
             f"proyek-lama={f['stale_project_name']}; "
             f"pujian-generik={f['generic_praise_opener']}; "
             f"tawaran-bantuan-generik={f['generic_help_offer']}")
        p = item.get("policy", {})
        emit(f"  policy_activity={p.get('activity_policy_active', False)}; "
             f"pertanyaan_tanpa_diminta={p.get('unprompted_question', False)}; "
             f"tawaran_bantuan_tanpa_diminta={p.get('unprompted_help_offer', False)}")
        if not args.metrics_only:
            emit("  Qwen: " + terminal_safe(item["response"]))
    summary = summarize_results(results)
    emit(f"[D2D3D] Ringkasan {summary['cases']} kasus; "
         f"{summary['hint_offered']} hint ditawarkan; "
         f"{summary['questions']} tanda tanya.")
    for flag, value in summary["flags"].items():
        emit(f"  {flag}: {value}")

    if args.cooldown:
        emit("[D2D3D] Running same-session cooldown ...")
        try:
            pair = run_pair(url=endpoint, model=args.model)
        except Exception as exc:
            emit(f"[D2D3D] ERROR cooldown: {type(exc).__name__}.")
            return 1
        for item in pair["steps"]:
            emit(f"  step={item['step']}; hint={item['hint_offered']}; "
                 f"questions={item['flags']['question_marks']}")
            p = item.get("policy", {})
            emit(f"    policy_activity={p.get('activity_policy_active', False)}; "
                 f"pertanyaan_tanpa_diminta={p.get('unprompted_question', False)}; "
                 f"tawaran_bantuan_tanpa_diminta={p.get('unprompted_help_offer', False)}")
            if not args.metrics_only:
                emit("  Qwen: " + terminal_safe(item["response"]))
        emit(f"  Jawaban identik: {pair['same_reply']} "
             "(indikator repetisi, bukan nilai kualitas final).")
        emit(f"  Tawaran bantuan berulang: {pair['repeated_help_offer']} "
             "(indikator heuristik, wajib review manual).")
    emit("[D2D3D] Evaluasi selesai. Review manual masih diperlukan: "
         "pertanyaan natural atau mengganggu tidak dapat diputuskan oleh regex.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
