import fs from "node:fs";
import path from "node:path";

const root = process.cwd();
const ortSrc = path.join(root, "node_modules", "onnxruntime-web", "dist");
const ortDst = path.join(root, "public", "ort");

if (fs.existsSync(ortSrc)) {
  fs.mkdirSync(ortDst, { recursive: true });
  for (const file of fs.readdirSync(ortSrc)) {
    if (file.endsWith(".wasm") || file.endsWith(".mjs")) {
      fs.copyFileSync(path.join(ortSrc, file), path.join(ortDst, file));
    }
  }
}

const repoRoot = path.resolve(root, "..");
const mlDst = path.join(root, "public", "ml");
fs.mkdirSync(mlDst, { recursive: true });

const assetsToCopy = [
  [path.join(repoRoot, "backend", "ml", "models", "crop_doctor_mobilenetv3.onnx"), path.join(mlDst, "crop_doctor_model.onnx")],
  [path.join(repoRoot, "backend", "ml", "disease_class_map.json"), path.join(mlDst, "crop_doctor_labels.json")],
  [path.join(repoRoot, "backend", "ml", "model_registry", "disease_knowledge_registry.json"), path.join(mlDst, "disease_knowledge_registry.json")],
];

for (const [src, dst] of assetsToCopy) {
  if (fs.existsSync(src)) {
    fs.copyFileSync(src, dst);
  }
}
