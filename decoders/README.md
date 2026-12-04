# Decoder Weights Directory

Place dataset-specific lightweight (<5 MB) JSON/NPZ decoder artifacts here:
- `decoders/tahoe/`
- `decoders/sciplex/`
- `decoders/parse/`
- `decoders/dong/`

Each directory holds:
- `decoder_weights.npz` or `decoder_weights.json` (BatchNorm1d + Linear + ReLU + exp soft-clamp parameters)
- `mean_delta_global.json`
- `kg_sentences.json`
