# Google Colab workflow

## Drive layout

Copy the complete `lddos_rebuild` directory to:

```text
MyDrive/LDDoS/lddos_rebuild/
```

Place newly collected canonical CSV files—not the quarantined legacy CSVs—in:

```text
MyDrive/LDDoS/data/canonical/
```

The notebook writes each training run to a new directory under:

```text
MyDrive/LDDoS/artifacts/training/
```

## Runtime

In Colab select **Runtime → Change runtime type → T4 GPU**. A paid Colab tier is not required for
correctness; it mainly changes availability and runtime duration.

The notebook deliberately does not preprocess or randomly split data itself. It calls the package
pipeline so local and Colab experiments use identical validation, split, scaler, architecture,
metrics, and evidence-manifest code.

Do not train on `legacy_audit.json` or the original `dataset_*.csv` files. They fail the canonical
measurement contract and are retained only to document why the original results cannot be reused.

