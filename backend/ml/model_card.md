# AgriVoice AI — Crop Doctor Vision Model Card

## Model Overview
- **Architecture**: `MobileNetV3-Small` (ImageNet-1K transfer learning + temperature scaling calibration `T=1.0`)
- **Runtime Format**: Self-contained ONNX (`crop_doctor_mobilenetv3.onnx`, size `5.94 MB`), shared across FastAPI (`onnxruntime`) and Android offline inference (`onnxruntime-android`).
- **Trained Classes**: `35` crop-disease / healthy / stress classes across verified open-licensed datasets.

## Public Datasets & Licenses
- **Rice Leaf Disease Image Dataset (3 Classes)** (`Public Academic GitHub Repository (No SPDX file; attribution preserved)`): Paddy/Rice leaf disease classes: Bacterial leaf blight, Brown spot, Leaf smut.
- **Chilli Leaf Disease Classification Dataset** (`CC-BY-4.0`): Indian field Chilli leaf classes: Cercospora leaf spot, Healthy, Murda complex (mites/thrips), Nutritional deficiency, Powdery mildew.
- **Cropped PlantDoc Dataset (IIT Gandhinagar)** (`CC-BY-4.0`): Real-field leaf photographs across Tomato, Potato, Corn/Maize, Bell Pepper, Soyabean, Squash, Grape, Apple, Peach, Cherry, Blueberry, Raspberry, Strawberry.

## Independent Held-Out Test Metrics (Measured, Never Fabricated)
- **Test Samples**: `329`
- **Overall Top-1 Accuracy**: `63.53%`
- **Macro F1-Score**: `58.99%` (Precision: `63.77%`, Recall: `59.52%`)
- **Weighted F1-Score**: `62.86%`
- **CPU Inference Latency**: `13.41 ms` mean (`29.42 ms` p95)
- **Out-of-Distribution / Dark / Non-Leaf Rejection**: `3/3` rejected cleanly

### Dataset-Wise Held-Out Accuracy
- `plantdoc`: `56.71%` (131/231)
- `chilli_leaf`: `85.00%` (68/80)
- `rice_leaf`: `55.56%` (10/18)

## Limitations & Clinical Safety
- Visual screening covers only the crops present in the training datasets. Farmers growing unsupported crops (e.g., Cotton, Wheat, Sugarcane, Banana, Mango, Onion, Groundnut, Brinjal) receive ICAR/KVK advisory guidance rather than forced predictions.
- Model predictions are preliminary triage assistance only—never a confirmed laboratory diagnosis.
