"""Build the self-contained final statistical-analysis Colab notebook."""
from pathlib import Path
import json
import textwrap


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "v2_5" / "LDDoS_final_statistical_analysis.ipynb"


def md(source):
    return {"cell_type": "markdown", "metadata": {}, "source": textwrap.dedent(source).strip().splitlines(True)}


def code(source):
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": textwrap.dedent(source).strip().splitlines(True),
    }


cells = [
    md(r"""
    # Final statistical analysis: LDDoS-aware TCP goodput forecasting

    This notebook performs the final **condition-level** analysis after training. It does not train,
    tune, overwrite, or merge models. It:

    - audits result completeness, hashes, model seeds, and matched condition sets;
    - uses the experimental condition as the independent unit;
    - averages fitted-seed errors before statistical inference;
    - computes paired condition-level effect estimates, bootstrap confidence intervals, sign-flip
      randomization tests, Wilcoxon sensitivity tests, and Holm-adjusted p-values;
    - evaluates cross-phase generalization and the no-throughput-history ablation;
    - exports publication-ready CSV/LaTeX tables, compact statistical figures, and a hash manifest.

    **Inference boundary.** The default label is `exploratory`. Change it to `confirmatory` only if
    the exact contrasts, outcome, and multiplicity family are documented in a frozen protocol that
    predates inspection of model results. Forecasting performance does not establish attack
    detection, prevention, RTO causality, or real-network generalization.
    """),
    code(r"""
    # Colab setup and immutable analysis configuration
    from pathlib import Path
    from datetime import datetime, timezone
    import hashlib
    import json
    import math
    import platform
    import sys

    import numpy as np
    import pandas as pd
    import matplotlib.pyplot as plt
    from scipy import stats

    try:
        from google.colab import drive
        drive.mount('/content/gdrive', force_remount=False)
    except ImportError:
        pass

    EXP = Path('/content/gdrive/MyDrive/LLDoS/experiments/real_v25_20261020T102127_684927Z')

    PROTOCOLS = {
        'main': {'results': 'results_main_merged', 'prepared': 'prep_main'},
        's1_to_s2': {'results': 'results_s1_to_s2', 'prepared': 'prep_s1_to_s2'},
        's12_to_s3': {'results': 'results_s12_to_s3', 'prepared': 'prep_s12_to_s3'},
        'no_throughput': {'results': 'results_nothr', 'prepared': 'prep_nothr'},
    }

    ANALYSIS_TAG = 'final_statistical_analysis_v1'
    OUT = EXP / ANALYSIS_TAG
    ANALYSIS_STATUS = 'exploratory'  # Change only with documentary preregistration evidence.
    ALPHA = 0.05
    N_BOOT = 20_000
    N_PERM = 100_000
    RNG_SEED = 20261020
    PRIMARY_PERIOD = 'TREATMENT'
    PRIMARY_METRIC = 'MAE'
    PRIMARY_MODEL = 'tcn_bilstm'

    assert ANALYSIS_STATUS in {'exploratory', 'confirmatory'}
    print('Experiment:', EXP)
    print('Exists:', EXP.exists())
    print('Analysis status:', ANALYSIS_STATUS)
    """),
    md(r"""
    ## 1. Audit helpers

    The audit fails closed: missing or inconsistent results stop the analysis. Stored hashes are
    recomputed before any statistical table is produced.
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


    def holm_adjust(pvalues):
        # Holm step-down adjusted p-values in original order.
        p = np.asarray(pvalues, dtype=float)
        if np.any(~np.isfinite(p)) or np.any((p < 0) | (p > 1)):
            raise ValueError('Invalid p-value supplied to Holm adjustment')
        order = np.argsort(p)
        ranked = p[order]
        adjusted_ranked = np.maximum.accumulate((len(p) - np.arange(len(p))) * ranked)
        adjusted_ranked = np.minimum(adjusted_ranked, 1.0)
        adjusted = np.empty_like(adjusted_ranked)
        adjusted[order] = adjusted_ranked
        return adjusted


    def verify_inventory(folder):
        inventory_path = folder / 'artifact_hashes.json'
        if not inventory_path.exists():
            raise FileNotFoundError(f'Missing artifact inventory: {inventory_path}')
        inventory = json.loads(inventory_path.read_text())
        mismatches = []
        for name, expected in inventory.items():
            path = folder / name
            if not path.is_file():
                mismatches.append(f'missing:{name}')
            elif sha256_file(path) != expected:
                mismatches.append(f'hash:{name}')
        if mismatches:
            raise RuntimeError(f'Artifact inventory failed for {folder.name}: {mismatches[:10]}')
        return len(inventory)


    def homogeneous_condition_metadata(splits):
        test = splits.loc[splits['split'].eq('test')].copy()
        if test.empty:
            raise RuntimeError('Test split is empty')
        fields = ['traffic_pattern', 'stage', 'tcp_variant', 'min_rto_ms']
        missing = [c for c in ['condition_id', *fields] if c not in test.columns]
        if missing:
            raise RuntimeError(f'run_splits.csv lacks metadata columns: {missing}')
        for field in fields:
            bad = test.groupby('condition_id')[field].nunique(dropna=False)
            if (bad > 1).any():
                raise RuntimeError(f'{field} is not homogeneous within test conditions')
        meta = test.groupby('condition_id', as_index=False)[fields].first()
        return meta.rename(columns={'condition_id': 'cond'}).assign(cond=lambda x: x.cond.astype(str))


    def load_protocol(label, spec):
        result = EXP / spec['results']
        prepared = EXP / spec['prepared']
        required = [
            'run_config.json', 'results_long.csv', 'results_summary_conditions.csv',
            'condition_errors.csv', 'results_summary_windows.csv', 'artifact_hashes.json'
        ]
        missing = [name for name in required if not (result / name).is_file()]
        if missing:
            raise RuntimeError(
                f'{label} is incomplete at {result}. Missing: {missing}. '
                'Wait for training to print Completed before running final analysis.'
            )
        if not (prepared / 'run_splits.csv').is_file():
            raise FileNotFoundError(prepared / 'run_splits.csv')

        config = json.loads((result / 'run_config.json').read_text())
        summary = pd.read_csv(result / 'results_summary_conditions.csv')
        conditions = pd.read_csv(result / 'condition_errors.csv')
        long = pd.read_csv(result / 'results_long.csv')
        splits = pd.read_csv(prepared / 'run_splits.csv')
        n_hashed = verify_inventory(result)

        for frame_name, frame in [('summary', summary), ('condition_errors', conditions), ('results_long', long)]:
            if frame.empty:
                raise RuntimeError(f'{label}: {frame_name} is empty')

        needed_condition_cols = {'cond', 'model', 'period', 'MAE', 'RMSE'}
        if not needed_condition_cols.issubset(conditions.columns):
            raise RuntimeError(f'{label}: condition_errors schema is incomplete')
        conditions['cond'] = conditions['cond'].astype(str)
        if conditions.duplicated(['cond', 'model', 'period']).any():
            raise RuntimeError(f'{label}: duplicate condition/model/period rows')
        if not np.isfinite(conditions[['MAE', 'RMSE']].to_numpy(float)).all():
            raise RuntimeError(f'{label}: non-finite condition errors')

        args = config.get('args', {})
        neural_models = list(args.get('models', []))
        seeds = [int(s) for s in args.get('seeds', [])]
        if not neural_models or not seeds:
            raise RuntimeError(f'{label}: model or seed list missing from run_config.json')
        ma_k = config.get('meta', {}).get('ma_k', 8)
        baselines = ['persistence', f'moving_avg{ma_k}', 'ridge']
        expected_models = baselines + neural_models
        missing_models = sorted(set(expected_models) - set(summary['model']))
        if missing_models:
            raise RuntimeError(f'{label}: models absent from final summary: {missing_models}')

        artifact_missing = []
        metric_pairs = set(zip(long['model'].astype(str), long['seed'].astype(int)))
        for model in neural_models:
            for seed in seeds:
                tag = f'{model}_s{seed}'
                names = [
                    f'ckpt_{tag}.pt', f'history_{tag}.csv',
                    f'predictions_{tag}.npz', f'per_run_{tag}.csv'
                ]
                artifact_missing += [name for name in names if not (result / name).is_file()]
                if (model, seed) not in metric_pairs:
                    artifact_missing.append(f'results_long:{model}:seed{seed}')
        if artifact_missing:
            raise RuntimeError(f'{label}: incomplete model/seed artifacts: {artifact_missing[:15]}')

        periods = sorted(conditions['period'].unique())
        for period in periods:
            part = conditions.loc[conditions.period.eq(period)]
            sets = part.groupby('model')['cond'].apply(set)
            reference = sets.iloc[0]
            unequal = [model for model, values in sets.items() if values != reference]
            if unequal:
                raise RuntimeError(f'{label}: unmatched condition sets in {period}: {unequal}')

        metadata = homogeneous_condition_metadata(splits)
        observed = set(conditions['cond'])
        known = set(metadata['cond'])
        if not observed.issubset(known):
            raise RuntimeError(f'{label}: condition_errors contains unknown test conditions')

        return {
            'label': label, 'result': result, 'prepared': prepared, 'config': config,
            'summary': summary, 'conditions': conditions.merge(metadata, on='cond', how='left', validate='many_to_one'),
            'long': long, 'splits': splits, 'models': expected_models,
            'neural_models': neural_models, 'seeds': seeds, 'n_hashed': n_hashed,
            'result_hash': sha256_file(result / 'results_summary_conditions.csv'),
            'condition_hash': sha256_file(result / 'condition_errors.csv'),
            'split_hash': sha256_file(prepared / 'run_splits.csv'),
        }
    """),
    code(r"""
    # Load all four protocols. This cell intentionally fails if any training job is unfinished.
    loaded = {name: load_protocol(name, spec) for name, spec in PROTOCOLS.items()}

    audit_rows = []
    for name, item in loaded.items():
        s = item['summary']
        c = item['conditions']
        audit_rows.append({
            'protocol': name,
            'models': s.model.nunique(),
            'configured_neural_models': len(item['neural_models']),
            'configured_seeds': len(item['seeds']),
            'test_runs': int(s.n_runs.max()),
            'test_conditions': int(s.n_conditions.max()),
            'periods': ','.join(sorted(c.period.unique())),
            'verified_inventory_files': item['n_hashed'],
            'status': 'PASS',
        })
    completion_audit = pd.DataFrame(audit_rows)
    display(completion_audit)
    print('All protocol audits passed.')
    """),
    md(r"""
    ## 2. Paired condition-level inference

    The estimand is the equal-condition mean error difference. For `candidate − reference`, a
    negative value favors the candidate. Confidence intervals resample paired conditions. The
    primary p-value is a two-sided paired sign-flip randomization test; Wilcoxon is reported only as
    a sensitivity analysis. No window is treated as an independent replicate.
    """),
    code(r"""
    def signflip_pvalue(differences, n_perm=N_PERM, seed=RNG_SEED):
        d = np.asarray(differences, dtype=float)
        d = d[np.isfinite(d)]
        if len(d) < 2:
            return np.nan
        observed = abs(d.mean())
        if np.allclose(d, 0):
            return 1.0
        # Exact enumeration is feasible through 20 paired conditions.
        if len(d) <= 20:
            codes = np.arange(1 << len(d), dtype=np.uint64)[:, None]
            bits = ((codes >> np.arange(len(d), dtype=np.uint64)) & 1).astype(np.int8)
            signs = 2 * bits - 1
            null = np.abs((signs * d).mean(axis=1))
            return float(np.mean(null >= observed - 1e-15))
        rng = np.random.default_rng(seed)
        extreme = 0
        done = 0
        block = 10_000
        while done < n_perm:
            size = min(block, n_perm - done)
            signs = rng.choice(np.array([-1.0, 1.0]), size=(size, len(d)))
            extreme += int(np.count_nonzero(np.abs((signs * d).mean(axis=1)) >= observed - 1e-15))
            done += size
        return float((extreme + 1) / (n_perm + 1))


    def bootstrap_mean_ci(values, n_boot=N_BOOT, seed=RNG_SEED):
        x = np.asarray(values, dtype=float)
        if len(x) < 2:
            return np.nan, np.nan
        rng = np.random.default_rng(seed)
        means = np.empty(n_boot, dtype=float)
        block = 2_000
        for start in range(0, n_boot, block):
            size = min(block, n_boot - start)
            idx = rng.integers(0, len(x), size=(size, len(x)))
            means[start:start + size] = x[idx].mean(axis=1)
        return tuple(np.quantile(means, [0.025, 0.975]))


    def paired_vectors(frame, candidate, reference, period, metric):
        part = frame.loc[frame.period.eq(period), ['cond', 'model', metric]]
        pivot = part.pivot(index='cond', columns='model', values=metric)
        missing = [m for m in [candidate, reference] if m not in pivot.columns]
        if missing:
            raise RuntimeError(f'Models unavailable for paired comparison: {missing}')
        pair = pivot[[candidate, reference]].dropna()
        if len(pair) < 2:
            raise RuntimeError('Fewer than two paired conditions')
        return pair


    def paired_comparison(frame, protocol, candidate, reference, period='TREATMENT', metric='MAE', seed=RNG_SEED):
        pair = paired_vectors(frame, candidate, reference, period, metric)
        diff = pair[candidate].to_numpy(float) - pair[reference].to_numpy(float)
        lo, hi = bootstrap_mean_ci(diff, seed=seed)
        try:
            wilcoxon_p = float(stats.wilcoxon(diff, alternative='two-sided', zero_method='wilcox').pvalue)
        except ValueError:
            wilcoxon_p = 1.0
        reference_mean = float(pair[reference].mean())
        delta = float(diff.mean())
        return {
            'protocol': protocol, 'analysis_status': ANALYSIS_STATUS, 'period': period, 'metric': metric,
            'candidate': candidate, 'reference': reference, 'n_conditions': len(pair),
            'candidate_mean': float(pair[candidate].mean()), 'reference_mean': reference_mean,
            'delta_candidate_minus_reference': delta, 'delta_ci_lo': float(lo), 'delta_ci_hi': float(hi),
            'relative_improvement_pct': float(-100 * delta / reference_mean) if reference_mean else np.nan,
            'paired_dz': float(delta / diff.std(ddof=1)) if len(diff) > 1 and diff.std(ddof=1) > 0 else np.nan,
            'probability_candidate_lower': float(np.mean(diff < 0) + 0.5 * np.mean(diff == 0)),
            'p_signflip': signflip_pvalue(diff, seed=seed), 'p_wilcoxon_sensitivity': wilcoxon_p,
        }


    def add_holm(frame, family_columns):
        out = frame.copy()
        out['p_holm'] = np.nan
        for _, idx in out.groupby(family_columns, dropna=False).groups.items():
            idx = list(idx)
            out.loc[idx, 'p_holm'] = holm_adjust(out.loc[idx, 'p_signflip'].to_numpy(float))
        out['reject_holm_0_05'] = out['p_holm'] < ALPHA
        out['ci_excludes_zero'] = (out['delta_ci_lo'] > 0) | (out['delta_ci_hi'] < 0)
        return out
    """),
    code(r"""
    # Primary main-protocol family. These contrasts are labelled by ANALYSIS_STATUS above.
    main_conditions = loaded['main']['conditions']
    primary_references = ['persistence', 'ridge', 'tcn', 'tcn_bilstm_attention']
    primary_rows = [
        paired_comparison(
            main_conditions, 'main', PRIMARY_MODEL, reference,
            period=PRIMARY_PERIOD, metric=PRIMARY_METRIC, seed=RNG_SEED + i
        )
        for i, reference in enumerate(primary_references)
    ]
    primary_tests = add_holm(pd.DataFrame(primary_rows), ['protocol', 'period', 'metric'])
    display(primary_tests.round(5))
    """),
    code(r"""
    # Secondary/exploratory within-protocol contrasts for the cross-phase evaluations.
    exploratory_rows = []
    for protocol in ['s1_to_s2', 's12_to_s3']:
        available = set(loaded[protocol]['conditions'].model)
        for metric in ['MAE', 'RMSE']:
            for i, reference in enumerate(['persistence', 'ridge', 'tcn', 'tcn_bilstm_attention']):
                if PRIMARY_MODEL in available and reference in available:
                    exploratory_rows.append(paired_comparison(
                        loaded[protocol]['conditions'], protocol, PRIMARY_MODEL, reference,
                        period=PRIMARY_PERIOD, metric=metric,
                        seed=RNG_SEED + 100 + len(exploratory_rows)
                    ))
    cross_phase_tests = add_holm(
        pd.DataFrame(exploratory_rows), ['protocol', 'period', 'metric']
    )
    display(cross_phase_tests.round(5))
    """),
    code(r"""
    # Paired no-throughput-history ablation on the exact main test conditions.
    def cross_frame_ablation(full_frame, ablated_frame, model=PRIMARY_MODEL, period=PRIMARY_PERIOD, metric=PRIMARY_METRIC):
        full = full_frame.loc[
            full_frame.period.eq(period) & full_frame.model.eq(model), ['cond', metric]
        ].rename(columns={metric: 'full_features'})
        ablated = ablated_frame.loc[
            ablated_frame.period.eq(period) & ablated_frame.model.eq(model), ['cond', metric]
        ].rename(columns={metric: 'without_throughput'})
        pair = full.merge(ablated, on='cond', how='inner', validate='one_to_one')
        if len(pair) != len(full) or len(pair) != len(ablated):
            raise RuntimeError('Feature ablation does not use the exact same held-out conditions')
        # Positive difference means removing throughput history worsened error.
        diff = pair.without_throughput.to_numpy(float) - pair.full_features.to_numpy(float)
        lo, hi = bootstrap_mean_ci(diff, seed=RNG_SEED + 900)
        try:
            wp = float(stats.wilcoxon(diff, alternative='two-sided', zero_method='wilcox').pvalue)
        except ValueError:
            wp = 1.0
        row = {
            'analysis_status': ANALYSIS_STATUS, 'model': model, 'period': period, 'metric': metric,
            'n_conditions': len(pair), 'full_feature_mean': float(pair.full_features.mean()),
            'without_throughput_mean': float(pair.without_throughput.mean()),
            'delta_without_minus_full': float(diff.mean()), 'delta_ci_lo': float(lo), 'delta_ci_hi': float(hi),
            'relative_degradation_pct': float(100 * diff.mean() / pair.full_features.mean()),
            'p_signflip': signflip_pvalue(diff, seed=RNG_SEED + 901),
            'p_wilcoxon_sensitivity': wp,
            'probability_without_is_worse': float(np.mean(diff > 0) + 0.5 * np.mean(diff == 0)),
        }
        return pd.DataFrame([row]), pair

    ablation_test, ablation_pairs = cross_frame_ablation(
        loaded['main']['conditions'], loaded['no_throughput']['conditions']
    )
    ablation_test['ci_excludes_zero'] = (
        (ablation_test.delta_ci_lo > 0) | (ablation_test.delta_ci_hi < 0)
    )
    display(ablation_test.round(5))
    """),
    md(r"""
    ## 3. Protocol and subgroup summaries

    Cross-phase protocols are summarized on their own held-out condition sets. Their absolute errors
    are not paired against the main split because they test different conditions. Subgroup tables are
    descriptive unless the corresponding contrasts were frozen in advance.
    """),
    code(r"""
    protocol_summary_parts = []
    for protocol, item in loaded.items():
        part = item['summary'].copy()
        part.insert(0, 'protocol', protocol)
        protocol_summary_parts.append(part)
    protocol_summary = pd.concat(protocol_summary_parts, ignore_index=True)
    display(
        protocol_summary.loc[protocol_summary.period.eq(PRIMARY_PERIOD)]
        .sort_values(['protocol', 'MAE'])
        .round(4)
    )


    def subgroup_bootstrap(frame, protocol, group_col, metric='MAE', period=PRIMARY_PERIOD):
        rows = []
        selected = frame.loc[frame.period.eq(period)].copy()
        for (model, level), part in selected.groupby(['model', group_col], dropna=False):
            values = part[metric].to_numpy(float)
            lo, hi = bootstrap_mean_ci(values, seed=RNG_SEED + len(rows)) if len(values) > 1 else (np.nan, np.nan)
            rows.append({
                'protocol': protocol, 'period': period, 'metric': metric,
                'subgroup': group_col, 'level': level, 'model': model,
                'n_conditions': len(values), 'mean': float(values.mean()),
                'ci_lo': float(lo), 'ci_hi': float(hi),
            })
        return rows


    subgroup_rows = []
    for protocol, item in loaded.items():
        for column in ['traffic_pattern', 'tcp_variant', 'min_rto_ms', 'stage']:
            subgroup_rows += subgroup_bootstrap(item['conditions'], protocol, column, metric='MAE')
            subgroup_rows += subgroup_bootstrap(item['conditions'], protocol, column, metric='RMSE')
    subgroup_summary = pd.DataFrame(subgroup_rows)
    display(
        subgroup_summary.loc[
            subgroup_summary.model.eq(PRIMARY_MODEL) & subgroup_summary.metric.eq(PRIMARY_METRIC)
        ].round(4)
    )
    """),
    md(r"""
    ## 4. Minimal statistical figures

    These figures communicate inferential results only. The separate visualization notebook should
    be used later for prediction traces, residual diagnostics, and final journal styling.
    """),
    code(r"""
    plt.rcParams.update({
        'font.size': 9, 'axes.titlesize': 10, 'axes.labelsize': 9,
        'figure.dpi': 140, 'savefig.dpi': 300,
        'axes.spines.top': False, 'axes.spines.right': False,
    })

    def main_mae_figure(summary):
        table = summary.loc[summary.period.eq(PRIMARY_PERIOD)].sort_values('MAE')
        fig, ax = plt.subplots(figsize=(7.2, 4.2))
        y = np.arange(len(table))
        xerr = np.vstack([table.MAE - table.MAE_lo, table.MAE_hi - table.MAE])
        colors = ['#1f4e79' if m == PRIMARY_MODEL else '#888888' for m in table.model]
        ax.errorbar(table.MAE, y, xerr=xerr, fmt='none', ecolor=colors, capsize=3, lw=1.2)
        ax.scatter(table.MAE, y, c=colors, s=32, zorder=3)
        ax.set_yticks(y, table.model.str.replace('_', ' ', regex=False))
        ax.set_xlabel('Condition-balanced treatment MAE (Mbps; 95% condition-bootstrap CI)')
        ax.set_title('Main held-out-condition evaluation')
        ax.grid(axis='x', alpha=.25)
        fig.tight_layout()
        return fig


    fig_main = main_mae_figure(loaded['main']['summary'])
    plt.show()

    fig, ax = plt.subplots(figsize=(7.2, 3.5))
    forest = primary_tests.iloc[::-1].reset_index(drop=True)
    y = np.arange(len(forest))
    ax.axvline(0, color='black', lw=.8)
    ax.errorbar(
        forest.delta_candidate_minus_reference, y,
        xerr=np.vstack([
            forest.delta_candidate_minus_reference - forest.delta_ci_lo,
            forest.delta_ci_hi - forest.delta_candidate_minus_reference,
        ]), fmt='o', color='#1f4e79', capsize=3
    )
    ax.set_yticks(y, ['vs ' + x.replace('_', ' ') for x in forest.reference])
    ax.set_xlabel('Paired MAE difference: TCN-BiLSTM − reference (Mbps)')
    ax.set_title('Main treatment-period paired condition differences')
    ax.grid(axis='x', alpha=.25)
    fig.tight_layout()
    fig_primary_forest = fig
    plt.show()
    """),
    md(r"""
    ## 5. Optional shuffled-label diagnostic

    This diagnostic is deliberately separate from the primary inference. Set the folder name only
    after a clean shuffled-label run finishes. A near-zero/negative test R² is reassuring but is not
    proof that all leakage is absent.
    """),
    code(r"""
    LEAKCHECK_FOLDER = 'results_leakcheck_final'
    leak_path = EXP / LEAKCHECK_FOLDER / 'results_long.csv'
    if leak_path.exists():
        leak = pd.read_csv(leak_path)
        shuffled = leak.loc[
            leak.model.astype(str).str.endswith('_SHUFFLED') & leak.group.eq('ALL_WINDOWS')
        ].copy()
        if shuffled.empty:
            raise RuntimeError('Leak-check folder exists but contains no shuffled-label result')
        display(shuffled[['model', 'seed', 'MAE', 'RMSE', 'R2']])
        if (shuffled.R2 >= 0.05).any():
            raise RuntimeError('Positive shuffled-label signal detected; investigate before claiming leakage control')
        leak_status = 'PASS_WITH_LIMITATION'
    else:
        shuffled = pd.DataFrame()
        leak_status = 'NOT_RUN'
        print('Shuffled-label diagnostic not found. Run it before final paper submission.')
    """),
    md(r"""
    ## 6. Export immutable analysis artifacts

    The export cell refuses to overwrite a prior analysis. Increment `ANALYSIS_TAG` for a revised
    analysis and record the reason. Both CSV and LaTeX versions of central tables are saved.
    """),
    code(r"""
    if OUT.exists() and any(OUT.iterdir()):
        raise RuntimeError(
            f'Analysis output already exists and will not be overwritten: {OUT}. '
            'Increment ANALYSIS_TAG for a documented revision.'
        )
    OUT.mkdir(parents=True, exist_ok=True)

    completion_audit.to_csv(OUT / 'completion_audit.csv', index=False)
    protocol_summary.to_csv(OUT / 'protocol_summary.csv', index=False)
    primary_tests.to_csv(OUT / 'primary_paired_tests.csv', index=False)
    cross_phase_tests.to_csv(OUT / 'cross_phase_paired_tests.csv', index=False)
    ablation_test.to_csv(OUT / 'throughput_history_ablation.csv', index=False)
    subgroup_summary.to_csv(OUT / 'subgroup_summary.csv', index=False)
    if not shuffled.empty:
        shuffled.to_csv(OUT / 'shuffled_label_diagnostic.csv', index=False)

    primary_tests.round(4).to_latex(OUT / 'primary_paired_tests.tex', index=False, escape=True)
    ablation_test.round(4).to_latex(OUT / 'throughput_history_ablation.tex', index=False, escape=True)
    protocol_summary.loc[protocol_summary.period.eq(PRIMARY_PERIOD)].round(4).to_latex(
        OUT / 'protocol_treatment_summary.tex', index=False, escape=True
    )

    fig_main.savefig(OUT / 'main_treatment_mae.pdf', bbox_inches='tight')
    fig_main.savefig(OUT / 'main_treatment_mae.png', bbox_inches='tight')
    fig_primary_forest.savefig(OUT / 'primary_paired_differences.pdf', bbox_inches='tight')
    fig_primary_forest.savefig(OUT / 'primary_paired_differences.png', bbox_inches='tight')

    inputs = {}
    for protocol, item in loaded.items():
        inputs[protocol] = {
            'results_folder': str(item['result']),
            'results_summary_sha256': item['result_hash'],
            'condition_errors_sha256': item['condition_hash'],
            'run_splits_sha256': item['split_hash'],
            'models': item['models'],
            'neural_seeds': item['seeds'],
        }

    manifest = {
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'analysis_status': ANALYSIS_STATUS,
        'alpha': ALPHA,
        'n_boot': N_BOOT,
        'n_permutations': N_PERM,
        'rng_seed': RNG_SEED,
        'primary_period': PRIMARY_PERIOD,
        'primary_metric': PRIMARY_METRIC,
        'primary_model': PRIMARY_MODEL,
        'leakcheck_status': leak_status,
        'python': platform.python_version(),
        'numpy': np.__version__,
        'pandas': pd.__version__,
        'scipy': stats.__version__ if hasattr(stats, '__version__') else None,
        'inputs': inputs,
    }
    (OUT / 'analysis_manifest.json').write_text(json.dumps(manifest, indent=2))

    output_hashes = {}
    for path in sorted(OUT.iterdir()):
        if path.is_file() and path.name != 'output_hashes.json':
            output_hashes[path.name] = sha256_file(path)
    (OUT / 'output_hashes.json').write_text(json.dumps(output_hashes, indent=2))

    print('FINAL ANALYSIS EXPORTED:', OUT)
    print('Files:', len(list(OUT.iterdir())))
    """),
    md(r"""
    ## Interpretation checklist

    Before copying results into the paper:

    1. Confirm that all four rows of `completion_audit.csv` are `PASS`.
    2. Report the paired effect estimate and confidence interval, not only a p-value.
    3. Use Holm-adjusted p-values for the declared primary comparison family.
    4. If `ANALYSIS_STATUS` is exploratory, use exploratory language in the manuscript.
    5. Treat a non-significant difference as insufficient evidence of superiority—not proof of equivalence.
    6. Report the attention variant even if it does not improve performance.
    7. Keep cross-phase results separate from the main held-out-condition result.
    8. Do not interpret the shuffled-label diagnostic as proof of no leakage.
    9. Bound all conclusions to the controlled ns-3 configuration until external validation exists.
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
