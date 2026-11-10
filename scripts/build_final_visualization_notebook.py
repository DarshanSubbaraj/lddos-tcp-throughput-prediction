"""Build the self-contained final results-visualization Colab notebook."""
from pathlib import Path
import json
import textwrap


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "v2_5" / "LDDoS_final_results_visualization.ipynb"


def md(source):
    return {"cell_type": "markdown", "metadata": {}, "source": textwrap.dedent(source).strip().splitlines(True)}


def code(source):
    return {
        "cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
        "source": textwrap.dedent(source).strip().splitlines(True),
    }


cells = [
    md(r"""
    # Final results visualization: LDDoS-aware TCP goodput forecasting

    This notebook creates publication figures only after the four training protocols and the final
    statistical analysis have completed. It is read-only with respect to datasets, checkpoints,
    predictions, and statistical tables.

    Scientific safeguards:

    - inferential plots use condition-balanced summaries and condition-bootstrap intervals;
    - cross-protocol plots do not imply paired comparisons across different test sets;
    - prediction traces use a deterministic, lexicographically first test run for each pattern;
    - seed-mean predictions are used only for descriptive plots and are explicitly labelled as such;
    - all inference remains in the statistical-analysis notebook;
    - figures do not imply attack detection, prevention, RTO causality, or real-network validity.
    """),
    code(r"""
    from pathlib import Path
    from datetime import datetime, timezone
    import hashlib
    import json
    import math
    import platform

    import numpy as np
    import pandas as pd
    import matplotlib as mpl
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    try:
        from google.colab import drive
        drive.mount('/content/gdrive', force_remount=False)
    except ImportError:
        pass

    EXP = Path('/content/gdrive/MyDrive/LLDoS/experiments/real_v25_20261020T102127_684927Z')
    STATS = EXP / 'final_statistical_analysis_v1'
    OUT = EXP / 'final_results_figures_v1'

    PROTOCOLS = {
        'Main held-out conditions': ('results_main_merged', 'prep_main'),
        'Phase I → Phase II': ('results_s1_to_s2', 'prep_s1_to_s2'),
        'Phases I+II → Phase III': ('results_s12_to_s3', 'prep_s12_to_s3'),
        'No throughput history': ('results_nothr', 'prep_nothr'),
    }

    PRIMARY_MODEL = 'tcn_bilstm'
    PERIOD = 'TREATMENT'
    FIG_FORMATS = ('pdf', 'png')
    DPI = 400
    MAX_SCATTER_POINTS = 25_000
    RANDOM_SEED = 20261020

    DISPLAY_NAMES = {
        'persistence': 'Persistence', 'moving_avg8': 'Moving average', 'ridge': 'Ridge',
        'cnn': 'CNN', 'lstm': 'LSTM', 'bilstm': 'BiLSTM', 'tcn': 'TCN',
        'cnn_bilstm': 'CNN–BiLSTM', 'tcn_bilstm': 'TCN–BiLSTM',
        'tcn_bilstm_attention': 'TCN–BiLSTM–Attention',
    }
    PATTERN_NAMES = {
        'none': 'Benign', 'benign': 'Benign', 'constant': 'Constant',
        'periodic': 'Periodic', 'aperiodic': 'Aperiodic',
    }
    PALETTE = {
        'persistence': '#9a9a9a', 'moving_avg8': '#b9b9b9', 'ridge': '#555555',
        'cnn': '#86b6d9', 'lstm': '#79a96b', 'bilstm': '#4f8f59', 'tcn': '#e69f00',
        'cnn_bilstm': '#8f6bb3', 'tcn_bilstm': '#1f4e79',
        'tcn_bilstm_attention': '#b33b3b',
    }

    print('Experiment exists:', EXP.exists())
    print('Statistical analysis exists:', STATS.exists())
    """),
    md(r"""
    ## 1. Integrity and completeness audit

    Every stored hash is recomputed before plotting. The notebook stops if statistical outputs,
    result summaries, predictions, or the prepared test corpus are incomplete.
    """),
    code(r"""
    def sha256_file(path, chunk=1024 * 1024):
        h = hashlib.sha256()
        with open(path, 'rb') as handle:
            while True:
                block = handle.read(chunk)
                if not block:
                    break
                h.update(block)
        return h.hexdigest()


    def verify_hash_file(folder, inventory_name):
        inventory_path = folder / inventory_name
        if not inventory_path.is_file():
            raise FileNotFoundError(inventory_path)
        inventory = json.loads(inventory_path.read_text())
        failures = []
        for name, expected in inventory.items():
            path = folder / name
            if not path.is_file():
                failures.append(f'missing:{name}')
            elif sha256_file(path) != expected:
                failures.append(f'hash:{name}')
        if failures:
            raise RuntimeError(f'Hash audit failed in {folder}: {failures[:12]}')
        return len(inventory)


    def load_protocol(display_name, result_name, prep_name):
        result = EXP / result_name
        prepared = EXP / prep_name
        required_result = [
            'run_config.json', 'results_summary_conditions.csv', 'condition_errors.csv',
            'results_long.csv', 'artifact_hashes.json'
        ]
        required_prepared = ['dataset.npz', 'meta.json', 'run_splits.csv']
        missing = [str(result / x) for x in required_result if not (result / x).is_file()]
        missing += [str(prepared / x) for x in required_prepared if not (prepared / x).is_file()]
        if missing:
            raise RuntimeError(f'{display_name} is incomplete. Missing: {missing[:10]}')
        n_verified = verify_hash_file(result, 'artifact_hashes.json')
        config = json.loads((result / 'run_config.json').read_text())
        summary = pd.read_csv(result / 'results_summary_conditions.csv')
        conditions = pd.read_csv(result / 'condition_errors.csv')
        splits = pd.read_csv(prepared / 'run_splits.csv')
        meta = json.loads((prepared / 'meta.json').read_text())
        args = config.get('args', {})
        neural_models = list(args.get('models', []))
        seeds = [int(x) for x in args.get('seeds', [])]
        if not neural_models or not seeds:
            raise RuntimeError(f'{display_name}: missing configured models or seeds')
        for model in neural_models:
            for seed in seeds:
                path = result / f'predictions_{model}_s{seed}.npz'
                if not path.is_file() or path.stat().st_size == 0:
                    raise RuntimeError(f'{display_name}: missing prediction {path.name}')
        if not {'model', 'period', 'MAE', 'RMSE', 'MAE_lo', 'MAE_hi', 'RMSE_lo', 'RMSE_hi'}.issubset(summary):
            raise RuntimeError(f'{display_name}: incomplete summary schema')
        return {
            'name': display_name, 'result': result, 'prepared': prepared, 'config': config,
            'summary': summary, 'conditions': conditions, 'splits': splits, 'meta': meta,
            'models': neural_models, 'seeds': seeds, 'verified_files': n_verified,
        }


    if not STATS.is_dir():
        raise RuntimeError('Run LDDoS_final_statistical_analysis.ipynb successfully before this notebook.')
    stats_verified = verify_hash_file(STATS, 'output_hashes.json')
    analysis_manifest = json.loads((STATS / 'analysis_manifest.json').read_text())
    protocols = {
        name: load_protocol(name, result, prepared)
        for name, (result, prepared) in PROTOCOLS.items()
    }

    audit = pd.DataFrame([
        {
            'protocol': name, 'models': item['summary'].model.nunique(),
            'test_runs': int(item['summary'].n_runs.max()),
            'test_conditions': int(item['summary'].n_conditions.max()),
            'verified_result_files': item['verified_files'], 'status': 'PASS'
        }
        for name, item in protocols.items()
    ])
    display(audit)
    print('Verified statistical-analysis files:', stats_verified)
    print('Inference label:', analysis_manifest['analysis_status'])
    """),
    md(r"""
    ## 2. Journal figure style and export helpers

    PDFs are vector outputs for the paper. PNGs are exported at 400 dpi for review and slide use.
    Figure captions are provided separately so plots remain readable at IEEE column widths.
    """),
    code(r"""
    mpl.rcParams.update({
        'font.family': 'DejaVu Sans', 'font.size': 8.5,
        'axes.titlesize': 9.5, 'axes.labelsize': 8.5,
        'xtick.labelsize': 7.5, 'ytick.labelsize': 7.5,
        'legend.fontsize': 7.5, 'figure.dpi': 140, 'savefig.dpi': DPI,
        'axes.spines.top': False, 'axes.spines.right': False,
        'axes.grid': False, 'pdf.fonttype': 42, 'ps.fonttype': 42,
    })

    figures = {}
    captions = {}

    def model_name(value):
        return DISPLAY_NAMES.get(value, value.replace('_', ' ').title())


    def save_figure(fig, stem, caption):
        figures[stem] = fig
        captions[stem] = caption
        return fig


    def condition_ci_error(table, metric):
        center = table[metric].to_numpy(float)
        lo = table[f'{metric}_lo'].to_numpy(float)
        hi = table[f'{metric}_hi'].to_numpy(float)
        return np.vstack([center - lo, hi - center])


    def seed_predictions(item, model):
        values = []
        for seed in item['seeds']:
            values.append(np.load(item['result'] / f'predictions_{model}_s{seed}.npz')['prediction'])
        lengths = {len(x) for x in values}
        if len(lengths) != 1:
            raise RuntimeError(f'Prediction lengths differ across seeds for {model}')
        return np.stack(values)
    """),
    md(r"""
    ## Figure R1 — Main held-out-condition model comparison

    MAE and RMSE are equal-condition means. Error bars are 95% condition-bootstrap intervals after
    per-run errors were averaged across fitted seeds. They are not window-level confidence intervals.
    """),
    code(r"""
    main = protocols['Main held-out conditions']
    table = main['summary'].loc[main['summary'].period.eq(PERIOD)].copy()
    order = table.sort_values('MAE').model.tolist()
    table['order'] = table.model.map({m: i for i, m in enumerate(order)})
    table = table.sort_values('order', ascending=False)

    fig, axes = plt.subplots(1, 2, figsize=(7.15, 4.25), sharey=True)
    y = np.arange(len(table))
    for ax, metric in zip(axes, ['MAE', 'RMSE']):
        colors = [PALETTE.get(m, '#777777') for m in table.model]
        for yi, (_, row) in zip(y, table.iterrows()):
            ax.errorbar(
                row[metric], yi,
                xerr=[[row[metric] - row[f'{metric}_lo']], [row[f'{metric}_hi'] - row[metric]]],
                fmt='o', color=PALETTE.get(row.model, '#777777'), capsize=2.5, lw=1.1, ms=4.5
            )
        ax.set_xlabel(f'Condition-balanced {metric} (Mbps)')
        ax.grid(axis='x', alpha=.22, lw=.6)
    axes[0].set_yticks(y, [model_name(m) for m in table.model])
    axes[0].set_title('(a) Mean absolute error')
    axes[1].set_title('(b) Root mean square error')
    fig.suptitle('Main treatment-period forecasting performance', y=1.01)
    fig.tight_layout()
    save_figure(
        fig, 'R1_main_model_comparison',
        'Condition-balanced treatment-period MAE and RMSE on held-out experimental conditions. '
        'Points average fitted-seed run errors before equal weighting of conditions; bars show 95% '
        'condition-bootstrap intervals.'
    )
    plt.show()
    """),
    md(r"""
    ## Figure R2 — Cross-phase generalization

    Each panel uses a different held-out condition set. Values can be compared descriptively across
    protocols, but they are not paired observations across panels.
    """),
    code(r"""
    generalization_protocols = [
        'Main held-out conditions', 'Phase I → Phase II', 'Phases I+II → Phase III'
    ]
    desired = ['persistence', 'ridge', 'tcn', 'tcn_bilstm', 'tcn_bilstm_attention']
    available = set.intersection(*[
        set(protocols[p]['summary'].model) for p in generalization_protocols
    ])
    shown = [m for m in desired if m in available]
    if PRIMARY_MODEL not in shown:
        raise RuntimeError('Primary model missing from a cross-phase protocol')

    fig, axes = plt.subplots(1, 3, figsize=(7.2, 3.2), sharey=False)
    global_max = 0.0
    panels = []
    for protocol in generalization_protocols:
        part = protocols[protocol]['summary']
        part = part.loc[part.period.eq(PERIOD) & part.model.isin(shown)].copy()
        part['rank'] = part.model.map({m: i for i, m in enumerate(shown)})
        part = part.sort_values('rank')
        panels.append(part)
        global_max = max(global_max, float(part.MAE_hi.max()))

    for ax, protocol, part in zip(axes, generalization_protocols, panels):
        y = np.arange(len(part))
        for yi, (_, row) in zip(y, part.iterrows()):
            ax.errorbar(
                row.MAE, yi,
                xerr=[[row.MAE - row.MAE_lo], [row.MAE_hi - row.MAE]],
                fmt='o', color=PALETTE.get(row.model, '#777777'), capsize=2.5, lw=1.0, ms=4
            )
        ax.set_yticks(y, [model_name(m) for m in part.model])
        ax.set_xlim(left=0, right=global_max * 1.08)
        ax.set_title(protocol)
        ax.grid(axis='x', alpha=.22, lw=.6)
        ax.set_xlabel('Treatment MAE (Mbps)')
    fig.suptitle('Generalization across experimental phases', y=1.03)
    fig.tight_layout()
    save_figure(
        fig, 'R2_cross_phase_generalization',
        'Condition-balanced treatment MAE for the main split and two cross-phase evaluations. '
        'Bars denote 95% condition-bootstrap intervals. Panels contain different test conditions '
        'and therefore are not treated as paired samples.'
    )
    plt.show()
    """),
    md(r"""
    ## Figure R3 — Throughput-history feature ablation

    Each point is one held-out condition evaluated under the exact same split. The diagonal denotes
    equal performance. Inferential values come from the paired analysis, not from visual inspection.
    """),
    code(r"""
    main_cond = pd.read_csv(main['result'] / 'condition_errors.csv')
    no_thr = protocols['No throughput history']
    no_thr_cond = pd.read_csv(no_thr['result'] / 'condition_errors.csv')

    full = main_cond.loc[
        main_cond.model.eq(PRIMARY_MODEL) & main_cond.period.eq(PERIOD), ['cond', 'MAE']
    ].rename(columns={'MAE': 'Full feature set'})
    reduced = no_thr_cond.loc[
        no_thr_cond.model.eq(PRIMARY_MODEL) & no_thr_cond.period.eq(PERIOD), ['cond', 'MAE']
    ].rename(columns={'MAE': 'Without throughput history'})
    pairs = full.merge(reduced, on='cond', validate='one_to_one')
    if len(pairs) != len(full) or len(pairs) != len(reduced):
        raise RuntimeError('No-throughput ablation is not paired on the exact main test conditions')

    ablation_stats = pd.read_csv(STATS / 'throughput_history_ablation.csv').iloc[0]
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 3.15))
    limit = max(pairs['Full feature set'].max(), pairs['Without throughput history'].max()) * 1.06
    axes[0].scatter(
        pairs['Full feature set'], pairs['Without throughput history'],
        s=26, alpha=.78, color=PALETTE[PRIMARY_MODEL], edgecolor='white', linewidth=.35
    )
    axes[0].plot([0, limit], [0, limit], '--', color='#666666', lw=1)
    axes[0].set(xlim=(0, limit), ylim=(0, limit), xlabel='Full feature-set MAE (Mbps)',
                ylabel='Without-throughput MAE (Mbps)', title='(a) Paired conditions')

    differences = pairs['Without throughput history'] - pairs['Full feature set']
    axes[1].axvline(0, color='#555555', lw=.9)
    jitter = np.random.default_rng(RANDOM_SEED).normal(0, .035, len(differences))
    axes[1].scatter(differences, jitter, s=24, alpha=.72, color='#777777')
    axes[1].errorbar(
        ablation_stats.delta_without_minus_full, 0.18,
        xerr=[[ablation_stats.delta_without_minus_full - ablation_stats.delta_ci_lo],
              [ablation_stats.delta_ci_hi - ablation_stats.delta_without_minus_full]],
        fmt='o', color=PALETTE[PRIMARY_MODEL], capsize=3, ms=5
    )
    axes[1].set_yticks([0, .18], ['Conditions', 'Mean (95% CI)'])
    axes[1].set_xlabel('MAE difference: without throughput − full (Mbps)')
    axes[1].set_title('(b) Paired degradation')
    axes[1].grid(axis='x', alpha=.22, lw=.6)
    fig.suptitle('Contribution of receiver-throughput history', y=1.02)
    fig.tight_layout()
    save_figure(
        fig, 'R3_throughput_history_ablation',
        'Paired condition-level comparison of the TCN–BiLSTM with and without receiver-throughput '
        'history. Positive differences indicate worse error after removing the feature. The mean '
        'difference and interval are obtained from the paired condition bootstrap.'
    )
    plt.show()
    """),
    md(r"""
    ## Figure R4 — Primary-model subgroup performance

    These subgroup intervals summarize heterogeneity and are descriptive unless the exact subgroup
    contrasts were frozen before results were inspected.
    """),
    code(r"""
    subgroup = pd.read_csv(STATS / 'subgroup_summary.csv')
    subgroup = subgroup.loc[
        subgroup.protocol.eq('main') & subgroup.period.eq(PERIOD) &
        subgroup.metric.eq('MAE') & subgroup.model.eq(PRIMARY_MODEL)
    ].copy()
    subgroup_order = ['traffic_pattern', 'tcp_variant', 'min_rto_ms', 'stage']
    titles = {
        'traffic_pattern': 'Traffic pattern', 'tcp_variant': 'TCP variant',
        'min_rto_ms': 'Minimum RTO', 'stage': 'Experimental phase'
    }

    fig, axes = plt.subplots(2, 2, figsize=(7.15, 5.0))
    for ax, group in zip(axes.flat, subgroup_order):
        part = subgroup.loc[subgroup.subgroup.eq(group)].copy()
        part['level_text'] = part.level.astype(str)
        if group == 'traffic_pattern':
            part['level_text'] = part.level_text.map(lambda x: PATTERN_NAMES.get(x, x.title()))
        elif group == 'min_rto_ms':
            part['level_text'] = part.level_text.str.replace('.0', '', regex=False) + ' ms'
        elif group == 'stage':
            part['level_text'] = 'Phase ' + part.level_text.str.replace('.0', '', regex=False)
        part = part.sort_values('mean', ascending=False)
        y = np.arange(len(part))
        for yi, (_, row) in zip(y, part.iterrows()):
            if np.isfinite(row.ci_lo) and np.isfinite(row.ci_hi):
                xerr = [[row['mean'] - row.ci_lo], [row.ci_hi - row['mean']]]
            else:
                xerr = None
            ax.errorbar(row['mean'], yi, xerr=xerr, fmt='o', color=PALETTE[PRIMARY_MODEL], capsize=2.5)
            ax.text(row['mean'], yi + .16, f"n={int(row.n_conditions)}", fontsize=6.5, ha='center')
        ax.set_yticks(y, part.level_text)
        ax.set_xlabel('Treatment MAE (Mbps)')
        ax.set_title(titles[group])
        ax.grid(axis='x', alpha=.22, lw=.6)
    fig.suptitle('TCN–BiLSTM error across held-out condition subgroups', y=1.01)
    fig.tight_layout()
    save_figure(
        fig, 'R4_primary_model_subgroups',
        'Descriptive condition-balanced treatment MAE of the TCN–BiLSTM across traffic, transport, '
        'minimum-RTO, and experimental-phase subgroups. Bars are subgroup condition-bootstrap '
        'intervals; n gives the number of held-out conditions.'
    )
    plt.show()
    """),
    md(r"""
    ## Figure R5 — Deterministic forecast traces

    For each traffic pattern, the lexicographically first held-out run is selected before looking at
    its error. The solid prediction is the mean across five fitted seeds and the band is their range.
    This seed-mean trace is descriptive and is not the primary single-fit performance estimand.
    """),
    code(r"""
    data = np.load(main['prepared'] / 'dataset.npz', allow_pickle=False)
    required_arrays = ['yraw_test', 'run_test', 'pat_test', 'treatment_test']
    missing_arrays = [key for key in required_arrays if key not in data.files]
    if missing_arrays:
        raise RuntimeError(f'Prepared dataset lacks trace arrays: {missing_arrays}')
    y = data['yraw_test'].astype(float)
    runs = data['run_test'].astype(str)
    patterns = data['pat_test'].astype(str)
    treatment = data['treatment_test'].astype(int)
    data.close()
    seed_pred = seed_predictions(main, PRIMARY_MODEL)
    if seed_pred.shape[1] != len(y):
        raise RuntimeError('Prediction length does not match the prepared main test target')

    preferred = ['none', 'benign', 'constant', 'periodic', 'aperiodic']
    present = list(dict.fromkeys(patterns.tolist()))
    ordered_patterns = []
    for value in preferred + sorted(present):
        if value in present and value not in ordered_patterns:
            ordered_patterns.append(value)
    if len(ordered_patterns) < 2:
        raise RuntimeError('Insufficient traffic-pattern coverage for traces')

    ncols = 2
    nrows = math.ceil(len(ordered_patterns) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(7.15, 2.35 * nrows), squeeze=False)
    stride_seconds = float(main['meta']['stride'] * main['meta']['sample_dt_s'])
    trace_records = []
    for ax, pattern in zip(axes.flat, ordered_patterns):
        candidate_runs = sorted(np.unique(runs[patterns == pattern]))
        chosen = candidate_runs[0]
        mask = runs == chosen
        target = y[mask]
        tr = treatment[mask]
        pred = seed_pred[:, mask]
        onset_candidates = np.flatnonzero(tr == 1)
        onset = int(onset_candidates[0]) if len(onset_candidates) else 0
        lo = max(0, onset - 40)
        hi = min(len(target), onset + 200)
        x = (np.arange(lo, hi) - onset) * stride_seconds
        mean_pred = pred.mean(axis=0)
        ax.fill_between(x, pred[:, lo:hi].min(axis=0), pred[:, lo:hi].max(axis=0),
                        color=PALETTE[PRIMARY_MODEL], alpha=.17, label='Range across seeds')
        ax.plot(x, target[lo:hi], color='#222222', lw=1.0, label='Observed')
        ax.plot(x, mean_pred[lo:hi], color=PALETTE[PRIMARY_MODEL], lw=1.15, label='Seed-mean prediction')
        ax.axvline(0, color='#b33b3b', ls='--', lw=.9)
        ax.set_title(PATTERN_NAMES.get(pattern, pattern.title()))
        ax.set_xlabel('Time relative to evaluation onset (s)')
        ax.set_ylabel('Receiver goodput (Mbps)')
        ax.grid(alpha=.17, lw=.5)
        trace_records.append({'pattern': pattern, 'selected_run': chosen})
    for ax in axes.flat[len(ordered_patterns):]:
        ax.axis('off')
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper center', ncol=3, frameon=False, bbox_to_anchor=(.5, 1.01))
    fig.suptitle('Representative deterministic held-out forecast traces', y=1.06)
    fig.tight_layout()
    selected_traces = pd.DataFrame(trace_records)
    save_figure(
        fig, 'R5_deterministic_forecast_traces',
        'Observed and TCN–BiLSTM forecast traces for the lexicographically first held-out run of '
        'each traffic pattern. Predictions show the descriptive mean and range across fitted seeds; '
        'the vertical line marks the evaluation-period onset.'
    )
    plt.show()
    display(selected_traces)
    """),
    md(r"""
    ## Supplementary diagnostics

    Window-level density and learning curves are descriptive. They must not be used to inflate the
    effective sample size or replace condition-level uncertainty.
    """),
    code(r"""
    # Supplement S1: descriptive predicted-versus-observed density and residual structure.
    mean_prediction = seed_pred.mean(axis=0)
    target_mask = treatment == 1
    indices = np.flatnonzero(target_mask)
    if len(indices) > MAX_SCATTER_POINTS:
        indices = np.random.default_rng(RANDOM_SEED).choice(indices, MAX_SCATTER_POINTS, replace=False)
    obs = y[indices]
    pred = mean_prediction[indices]
    residual = pred - obs

    fig, axes = plt.subplots(1, 2, figsize=(7.15, 3.15))
    hb = axes[0].hexbin(obs, pred, gridsize=55, bins='log', mincnt=1, cmap='Blues')
    bound = max(float(obs.max()), float(pred.max()))
    axes[0].plot([0, bound], [0, bound], '--', color='#555555', lw=.9)
    axes[0].set(xlabel='Observed goodput (Mbps)', ylabel='Seed-mean prediction (Mbps)',
                title='(a) Prediction density')
    fig.colorbar(hb, ax=axes[0], label='log10 count')
    axes[1].hexbin(obs, residual, gridsize=55, bins='log', mincnt=1, cmap='Greys')
    axes[1].axhline(0, color='#b33b3b', ls='--', lw=.9)
    axes[1].set(xlabel='Observed goodput (Mbps)', ylabel='Prediction residual (Mbps)',
                title='(b) Residual structure')
    fig.suptitle('Descriptive treatment-window diagnostics', y=1.02)
    fig.tight_layout()
    save_figure(
        fig, 'S1_prediction_residual_density',
        'Descriptive treatment-window density for the seed-mean TCN–BiLSTM prediction and residual. '
        'Windows are correlated and are not treated as independent inferential units.'
    )
    plt.show()

    # Supplement S2: main-protocol learning histories for the primary model.
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 3.0), sharex=True)
    for seed in main['seeds']:
        path = main['result'] / f'history_{PRIMARY_MODEL}_s{seed}.csv'
        if not path.is_file():
            raise FileNotFoundError(path)
        history = pd.read_csv(path)
        axes[0].plot(history.epoch, history.train, alpha=.75, lw=1, label=f'Seed {seed}')
        axes[1].plot(history.epoch, history.val, alpha=.75, lw=1, label=f'Seed {seed}')
    axes[0].set(title='(a) Training loss', xlabel='Epoch', ylabel='Normalized Smooth-L1 loss')
    axes[1].set(title='(b) Validation loss', xlabel='Epoch', ylabel='Normalized Smooth-L1 loss')
    for ax in axes:
        ax.grid(alpha=.2, lw=.5)
    axes[1].legend(frameon=False, ncol=2)
    fig.suptitle('TCN–BiLSTM optimization histories', y=1.02)
    fig.tight_layout()
    save_figure(
        fig, 'S2_primary_model_learning_curves',
        'Training and validation Smooth-L1 loss for the five TCN–BiLSTM initialization seeds in '
        'the main protocol. Early stopping uses validation loss.'
    )
    plt.show()
    """),
    md(r"""
    ## Export figures, captions, selections, and hashes

    The export is immutable: a non-empty output directory is never overwritten. Increment the
    folder name for a documented visual revision.
    """),
    code(r"""
    if OUT.exists() and any(OUT.iterdir()):
        raise RuntimeError(
            f'Figure output already exists and will not be overwritten: {OUT}. '
            'Use a versioned output name for a documented revision.'
        )
    OUT.mkdir(parents=True, exist_ok=True)

    for stem, fig in figures.items():
        for suffix in FIG_FORMATS:
            fig.savefig(OUT / f'{stem}.{suffix}', bbox_inches='tight', dpi=DPI)

    pd.DataFrame([
        {'figure': stem, 'caption': captions[stem]} for stem in figures
    ]).to_csv(OUT / 'figure_captions.csv', index=False)
    selected_traces.to_csv(OUT / 'selected_trace_runs.csv', index=False)
    audit.to_csv(OUT / 'visualization_input_audit.csv', index=False)

    manifest = {
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'experiment': str(EXP), 'statistics_folder': str(STATS),
        'statistics_manifest_sha256': sha256_file(STATS / 'analysis_manifest.json'),
        'inference_label': analysis_manifest['analysis_status'],
        'primary_model': PRIMARY_MODEL, 'period': PERIOD,
        'trace_selection_rule': 'lexicographically first held-out run within each traffic pattern',
        'trace_prediction_display': 'mean and range across fitted seeds; descriptive only',
        'figure_formats': list(FIG_FORMATS), 'dpi': DPI,
        'python': platform.python_version(), 'numpy': np.__version__,
        'pandas': pd.__version__, 'matplotlib': mpl.__version__,
        'inputs': {
            name: {
                'results_summary_sha256': sha256_file(item['result'] / 'results_summary_conditions.csv'),
                'condition_errors_sha256': sha256_file(item['result'] / 'condition_errors.csv'),
                'dataset_sha256': sha256_file(item['prepared'] / 'dataset.npz'),
            }
            for name, item in protocols.items()
        },
    }
    (OUT / 'visualization_manifest.json').write_text(json.dumps(manifest, indent=2))

    output_hashes = {}
    for path in sorted(OUT.iterdir()):
        if path.is_file() and path.name != 'output_hashes.json':
            output_hashes[path.name] = sha256_file(path)
    (OUT / 'output_hashes.json').write_text(json.dumps(output_hashes, indent=2))

    print('FINAL FIGURES EXPORTED:', OUT)
    print('Figures:', ', '.join(figures))
    print('Files:', len(list(OUT.iterdir())))
    """),
    md(r"""
    ## Reporting rules

    - Use Figure R1 for the main architecture comparison.
    - Use Figure R2 to discuss generalization, without treating its panels as paired tests.
    - Use Figure R3 for the throughput-history feature contribution.
    - Use Figure R4 to describe heterogeneity, not to make uncorrected subgroup significance claims.
    - Use Figure R5 only as a deterministic illustrative trace; do not select a visually favorable run.
    - State that S1 uses correlated windows for visualization only.
    - Report numerical inference from the statistical tables, not values estimated from plot pixels.
    """),
]

notebook = {
    "cells": cells,
    "metadata": {
        "colab": {"name": OUT.name, "provenance": []},
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

OUT.write_text(json.dumps(notebook, indent=1), encoding="utf-8")
print(OUT)
