"""S13-D2D3D — optional local dialogue evaluation.

Usage:
  python -m scripts.evaluate_natural_dialogue
  python -m scripts.evaluate_natural_dialogue --live-local --case project-gentle
  python -m scripts.evaluate_natural_dialogue --live-local --cooldown

Nothing runs against the actual user memory. Every evaluation uses a
TemporaryDirectory; only synthetic messages enter the local Ollama prompt.
"""
import argparse
import sys
from statistics import median

from satou.settings import Settings

from satou.evaluation.natural_dialogue import (
    SCENARIOS, scenario_ids, validate_loopback_url,
    execute_scenario, execute_cooldown_pair, summarize_results,
)

DEFAULT_MODEL = Settings().chat_model
DEFAULT_URL = "http://127.0.0.1:11434"


def terminal_safe(text):
    """Keep arbitrary model output from emitting terminal control sequences."""
    if type(text) is not str:
        return ""
    return "".join(c if c.isprintable() else " " for c in text)[:900]


def make_parser():
    parser = argparse.ArgumentParser(
        description="Isolated natural local-model initiative quality evaluation.")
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
        "--repeat", type=int, choices=range(1, 6), default=1,
        metavar="{1,2,3,4,5}",
        help="Run each synthetic scenario and cooldown in 1-5 independent trials.")
    parser.add_argument(
        "--shadow-retry", action="store_true",
        help="Experimental one-shot extra candidate in isolated evaluation; never used as reply.")
    parser.add_argument(
        "--latency", action="store_true",
        help="Show wall-clock assistant.reply and shadow timings; not TTS latency.")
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
        if args.repeat > 1:
            emit(f"  jumlah percobaan per kasus: {args.repeat}; tidak ada panggilan Ollama tanpa --live-local.")
        emit("[D2D3D] PLAN ONLY. Tidak ada panggilan Ollama. "
             "Gunakan --live-local untuk menjalankan model lokal nyata.")
        return 0

    results = []
    for trial in range(1, args.repeat + 1):
        if args.repeat > 1:
            emit(f"[D2D3D] Trial {trial}/{args.repeat} (sandbox terpisah).")
        for scenario in selected:
            emit(f"[D2D3D] Running {scenario.code} ...")
            try:
                if args.shadow_retry:
                    item = run(scenario, url=endpoint, model=args.model,
                               shadow_retry=True)
                else:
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
                 f"tawaran_bantuan_tanpa_diminta={p.get('unprompted_help_offer', False)}; "
             f"asumsi_pribadi_tanpa_bukti={p.get('unsupported_personal_assumption', False)}")
            if not args.metrics_only:
                emit("  Model: " + terminal_safe(item["response"]))
            if args.latency:
                emit(f"  latency_reply_ms={item['latency_ms']:.1f} "
                     "(assistant.reply; bukan voice/TTS)")
            if args.shadow_retry:
                shadow = item.get("shadow_retry")
                if shadow is None:
                    emit("  shadow_retry=skipped (no detected violation)")
                else:
                    flags = shadow["policy"]
                    emit(f"  shadow_retry=generated; "
                         f"pertanyaan={flags['unprompted_question']}; "
                         f"tawaran={flags['unprompted_help_offer']}; "
                         f"asumsi={flags['unsupported_personal_assumption']}")
                    grounding = shadow.get("grounding", {})
                    emit(f"  shadow_grounding: "
                         f"kontradiksi_selesai={grounding.get('completion_conflict', False)}; "
                         f"dugaan_fokus={grounding.get('inferred_focus', False)}; "
                         f"penilaian_tanpa_bukti={grounding.get('unsupported_appraisal', False)}")
                    if args.latency:
                        emit(f"  latency_shadow_ms={shadow['latency_ms']:.1f} "
                             "(generasi tambahan, tidak digunakan)")
                    if not args.metrics_only:
                        emit("  Kandidat (tidak dipakai): " +
                             terminal_safe(shadow["candidate"]))
    if args.shadow_retry:
        attempts = [x["shadow_retry"] for x in results
                    if x.get("shadow_retry") is not None]
        cleared = sum(not any(x["policy"][k] for k in (
            "unprompted_question", "unprompted_help_offer",
            "unsupported_personal_assumption")) for x in attempts)
        review = sum(any(x.get("grounding", {}).get(k, False) for k in (
            "completion_conflict", "inferred_focus", "unsupported_appraisal"))
            for x in attempts)
        emit(f"[D2D3G.1] Kandidat terisolasi: {len(attempts)}; "
             f"tanpa pelanggaran terdeteksi: {cleared}/{len(attempts)}. "
             "Respons asli TIDAK diganti.")
        emit(f"[D2D3G.2] Kandidat dengan sinyal grounding: "
             f"{review}/{len(attempts)}. "
             "Lolos heuristik bukan jaminan kebenaran; review manual wajib.")
    summary = summarize_results(results)
    emit(f"[D2D3D] Ringkasan {summary['cases']} kasus; "
         f"{summary['hint_offered']} hint ditawarkan; "
         f"{summary['questions']} tanda tanya.")
    for flag, value in summary["flags"].items():
        emit(f"  {flag}: {value}")

    cooldown_pairs = []
    if args.cooldown:
        for trial in range(1, args.repeat + 1):
            if args.repeat > 1:
                emit(f"[D2D3D] Cooldown trial {trial}/{args.repeat}.")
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
                     f"tawaran_bantuan_tanpa_diminta={p.get('unprompted_help_offer', False)}; "
                 f"asumsi_pribadi_tanpa_bukti={p.get('unsupported_personal_assumption', False)}")
                if not args.metrics_only:
                    emit("  Model: " + terminal_safe(item["response"]))
                if args.latency:
                    emit(f"  cooldown_reply_ms={item['latency_ms']:.1f}")
            emit(f"  Jawaban identik: {pair['same_reply']} "
                 "(indikator repetisi, bukan nilai kualitas final).")
            emit(f"  Tawaran bantuan berulang: {pair['repeated_help_offer']} "
                 "(indikator heuristik, wajib review manual).")
            cooldown_pairs.append(pair)
    if args.repeat > 1:
        policy_rows = [row.get("policy", {}) for row in results]
        active = [row for row in policy_rows if row.get("activity_policy_active")]
        emit(f"[D2D3F.4] {len(results)} respons; {len(active)} laporan aktivitas.")
        emit(f"  pelanggaran_pertanyaan={sum(bool(row.get('unprompted_question')) for row in active)}/{len(active)}")
        emit(f"  pelanggaran_tawaran={sum(bool(row.get('unprompted_help_offer')) for row in active)}/{len(active)}")
        emit(f"  asumsi_pribadi_tanpa_bukti={sum(bool(row.get('unsupported_personal_assumption')) for row in active)}/{len(active)}")
        if cooldown_pairs:
            steps = [step for pair in cooldown_pairs for step in pair["steps"]]
            active_steps = [step.get("policy", {}) for step in steps
                            if step.get("policy", {}).get("activity_policy_active")]
            emit(f"  cooldown_pertanyaan={sum(bool(row.get('unprompted_question')) for row in active_steps)}/{len(active_steps)}")
            emit(f"  cooldown_tawaran={sum(bool(row.get('unprompted_help_offer')) for row in active_steps)}/{len(active_steps)}")
            emit(f"  cooldown_asumsi_pribadi={sum(bool(row.get('unsupported_personal_assumption')) for row in active_steps)}/{len(active_steps)}")
            emit(f"  cooldown_tawaran_berulang={sum(bool(pair['repeated_help_offer']) for pair in cooldown_pairs)}/{len(cooldown_pairs)}")
    if args.latency:
        original_times = [float(row["latency_ms"]) for row in results]
        emit(f"[D2D3H1] Latensi reply: median={median(original_times):.1f} ms; "
             f"max={max(original_times):.1f} ms; n={len(original_times)}. "
             "Termasuk routing + pemrosesan lokal; tidak termasuk STT/TTS.")
        shadow_times = [float(row["shadow_retry"]["latency_ms"]) for row in results
                        if row.get("shadow_retry") is not None]
        if shadow_times:
            emit(f"[D2D3H1] Biaya shadow tambahan: median={median(shadow_times):.1f} ms; "
                 f"n={len(shadow_times)}; bukan respons produksi.")
        if cooldown_pairs:
            cooldown_times = [float(step["latency_ms"]) for pair in cooldown_pairs
                              for step in pair["steps"]]
            emit(f"[D2D3H1] Latensi cooldown: median={median(cooldown_times):.1f} ms; "
                 f"n={len(cooldown_times)}.")
        emit("[D2D3H1] Hasil dipengaruhi cold/warm load, CPU/GPU offload, "
             "token jawaban, dan context. Bandingkan pada kondisi perangkat serupa.")
    # Counts are observational; sampled model outputs are not deterministic.
    emit("[D2D3D] Evaluasi selesai. Review manual masih diperlukan: "
         "pertanyaan natural atau mengganggu tidak dapat diputuskan oleh regex.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
