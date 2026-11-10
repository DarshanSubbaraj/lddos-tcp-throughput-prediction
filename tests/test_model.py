import pytest

try:
    import torch
except (ImportError, OSError) as exc:
    pytest.skip(f"PyTorch runtime unavailable in this environment: {exc}", allow_module_level=True)

from lddos_research.model import TCNBiLSTM


def test_model_output_and_attention_shapes():
    model = TCNBiLSTM(input_features=6, tcn_channels=(8, 8), lstm_hidden=5, dropout=0)
    prediction, attention = model(torch.randn(4, 40, 6), return_attention=True)
    assert prediction.shape == (4,)
    assert attention.shape == (4, 40)
    assert torch.allclose(attention.sum(dim=1), torch.ones(4), atol=1e-6)

