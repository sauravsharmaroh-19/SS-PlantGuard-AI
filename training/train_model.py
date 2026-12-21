"""Train, evaluate and export PlantGuard AI from the Day 2 manifest.
Run on a GPU if available. No model is produced until this script actually runs.
"""
from __future__ import annotations
import argparse
from collections import Counter
import csv
from pathlib import Path, PurePosixPath
import json
import math
import os
import sys
import time
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SPLITS = ("train", "val", "test")
SIZE = 224


def load_manifest(source, prepared, expected_labels):
    """Validate labels, split coverage, paths and known grouping before training."""
    source = source.resolve()
    labels = json.loads((prepared / "labels.json").read_text(encoding="utf-8"))
    if not isinstance(labels, list) or len(labels) != 38 or len(set(labels)) != 38 or set(labels) != set(expected_labels):
        raise ValueError("labels.json must match all 38 official catalog categories.")
    data = {split: [] for split in SPLITS}
    seen_paths = set()
    groups = {key: {} for key in ("group_id", "leaf_id", "sha256_pixels")}
    with (prepared / "manifest.csv").open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {"split", "path", "class_id", "class_index", *groups}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("manifest.csv is missing required columns.")
        for row in reader:
            split = row["split"]
            label = row["class_id"]
            idx = int(row["class_index"])
            rel = PurePosixPath(row["path"])
            if split not in data or not 0 <= idx < len(labels) or labels[idx] != label:
                raise ValueError(f"Invalid manifest class or split: {row}")
            if rel.is_absolute() or ".." in rel.parts or len(rel.parts) != 2 or rel.parts[0] != label or "\\" in str(rel):
                raise ValueError(f"Unsafe or mismatched image path: {rel}")
            path = (source / Path(*rel.parts)).resolve()
            if not path.is_relative_to(source) or not path.is_file():
                raise ValueError(f"Missing image or unsafe path: {path}")
            if path in seen_paths:
                raise ValueError(f"Duplicate path in manifest: {path}")
            seen_paths.add(path)
            for key, bucket in groups.items():
                value = row[key]
                if not value or bucket.setdefault(value, split) != split:
                    raise ValueError(f"Known group leakage / invalid {key}: {value}")
            data[split].append((str(path), idx))
    for split, rows in data.items():
        if len(set(y for _,y in rows)) != len(labels):
            raise ValueError(f"Split {split} does not cover all 38 labels.")
    report_path = prepared / "dataset_report.json"
    if report_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report.get("known_group_leakage") is not False:
            raise ValueError("Day 2 dataset report does not confirm the known-group checks.")
        if report["split_counts"] != {key:len(rows) for key,rows in data.items()}:
            raise ValueError("Manifest counts do not match dataset_report.json.")
    return labels, data


def class_weights(rows, classes):
    counts = Counter(index for _,index in rows)
    # Moderated inverse-frequency weighting for the strong class imbalance.
    mean = len(rows) / classes
    return {i:float(np.clip(math.sqrt(mean/counts[i]), 0.5, 4.0)) for i in range(classes)}


def decode_rgb(path):
    if isinstance(path,np.ndarray):
        path=path.item()
    path = os.fsdecode(path)
    with Image.open(path) as image:
        rgb=ImageOps.exif_transpose(image).convert("RGB")
        image=rgb.resize((SIZE,SIZE),Image.Resampling.BILINEAR)
        return np.asarray(image,dtype=np.float32)


def quality_summary(probs, truth, threshold, margin):
    ranks=np.argsort(probs,axis=1)
    top=ranks[:,-1]; second=ranks[:,-2]
    selected=(probs[np.arange(len(probs)),top]>=threshold)&((probs[np.arange(len(probs)),top]-probs[np.arange(len(probs)),second])>=margin)
    count=int(selected.sum())
    return {"accepted":count,"coverage":float(count/len(truth)),
            "accepted_accuracy":float((top[selected]==truth[selected]).mean()) if count else None}


def choose_thresholds(probs, truth, target=0.95):
    candidates=[]
    for threshold in [0.50,0.55,0.60,0.65,0.70,0.75,0.80,0.85,0.90,0.95,0.97,0.99]:
        for margin in [0.05,0.10,0.12,0.15,0.20,0.30]:
            summary=quality_summary(probs,truth,threshold,margin)
            if summary["accepted"]>=min(100,max(1,len(truth)//10)) and summary["accepted_accuracy"] is not None and summary["accepted_accuracy"]>=target:
                candidates.append((summary["coverage"],summary["accepted_accuracy"],threshold,margin,summary))
    if candidates:
        _,_,threshold,margin,summary=max(candidates)
        return threshold,margin,True,summary
    threshold,margin=0.99,0.20
    return threshold,margin,False,quality_summary(probs,truth,threshold,margin)


def make_dataset(tf, rows, batch_size, training, seed, threads):
    paths,labels=zip(*rows)
    ds=tf.data.Dataset.from_tensor_slices((list(paths),list(labels)))
    if training: ds=ds.shuffle(min(len(rows),4096),seed=seed,reshuffle_each_iteration=True)
    def load(path,label):
        image=tf.numpy_function(decode_rgb,[path],tf.float32)
        image.set_shape((SIZE,SIZE,3))
        return image,tf.cast(label,tf.int32)
    opts=tf.data.Options()
    opts.experimental_deterministic=True
    opts.threading.private_threadpool_size=threads
    ds=ds.with_options(opts).map(load,num_parallel_calls=threads)
    return ds.batch(batch_size).prefetch(1)


def model_builder(tf, classes):
    inputs=tf.keras.Input(shape=(SIZE,SIZE,3),dtype=tf.float32,name="rgb")
    augmentation=tf.keras.Sequential([
        tf.keras.layers.RandomFlip("horizontal"),
        tf.keras.layers.RandomRotation(0.06,fill_mode="reflect"),
        tf.keras.layers.RandomZoom(0.10,fill_mode="reflect"),
        tf.keras.layers.RandomContrast(0.10),
    ],name="train_augmentation")
    backbone=tf.keras.applications.MobileNetV3Small(input_shape=(SIZE,SIZE,3),include_top=False,weights="imagenet",include_preprocessing=True)
    backbone.trainable=False
    x=augmentation(inputs)
    x=backbone(x,training=False)
    x=tf.keras.layers.GlobalAveragePooling2D()(x)
    x=tf.keras.layers.Dropout(0.25)(x)
    outputs=tf.keras.layers.Dense(classes,activation="softmax",dtype="float32",name="probabilities")(x)
    return tf.keras.Model(inputs,outputs,name="SS_PlantGuard_AI"),backbone


def compile_model(tf,model,learning_rate):
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate),loss="sparse_categorical_crossentropy",metrics=["accuracy"])


def train_stage(tf,model,train,val,weights,output,stage,epochs):
    best=output/f"{stage}_best.keras"
    callbacks=[
        tf.keras.callbacks.ModelCheckpoint(str(best),monitor="val_loss",save_best_only=True,mode="min"),
        tf.keras.callbacks.EarlyStopping(monitor="val_loss",patience=3,restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss",factor=0.3,patience=1,min_lr=1e-7),
        tf.keras.callbacks.CSVLogger(str(output/f"{stage}_history.csv")),
        tf.keras.callbacks.TerminateOnNaN(),
    ]
    history=model.fit(train,validation_data=val,epochs=epochs,class_weight=weights,callbacks=callbacks,verbose=1)
    losses=[v for v in history.history.get("val_loss",[]) if math.isfinite(v)]
    if not losses or not best.exists():
        raise RuntimeError(f"No valid checkpoint in {stage}")
    return best,min(losses)


def export_tflite(tf,model,destination):
    # Rebuild a pure inference graph without random training-only transformations.
    # The trained MobileNet backbone already contains 0..255 preprocessing.
    inference_input=tf.keras.Input(shape=(SIZE,SIZE,3),dtype=tf.float32,name="rgb")
    backbone=next(layer for layer in model.layers if isinstance(layer,tf.keras.Model) and "mobilenet" in layer.name.lower())
    x=backbone(inference_input,training=False)
    pool=next(layer for layer in model.layers if isinstance(layer,tf.keras.layers.GlobalAveragePooling2D))
    x=pool(x)
    classifier=model.get_layer("probabilities")
    out=classifier(x)
    inference=tf.keras.Model(inference_input,out,name="plantguard_inference")
    # Explicit fixed batch-1 graph satisfies the existing Flask runtime contract.
    @tf.function(input_signature=[tf.TensorSpec((1,SIZE,SIZE,3),tf.float32,name="rgb")])
    def serve(rgb):
        return {"probabilities":inference(rgb,training=False)}
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        tf.saved_model.save(inference,tmp,signatures={"serving_default":serve.get_concrete_function()})
        converter=tf.lite.TFLiteConverter.from_saved_model(tmp)
        converter.optimizations=[tf.lite.Optimize.DEFAULT]
        converter.target_spec.supported_ops=[tf.lite.OpsSet.TFLITE_BUILTINS]
        content=converter.convert()
    destination.write_bytes(content)
    return inference


def tflite_probabilities(tf,model_path,rows,num_classes):
    interpreter=tf.lite.Interpreter(model_path=str(model_path),num_threads=2)
    interpreter.allocate_tensors()
    inputs=interpreter.get_input_details(); outputs=interpreter.get_output_details()
    if len(inputs)!=1 or len(outputs)!=1:
        raise ValueError("Exported model is not a single-input, single-output classifier.")
    inp,out=inputs[0],outputs[0]
    if tuple(inp["shape"])!=(1,SIZE,SIZE,3) or inp["dtype"]!=np.float32 or tuple(out["shape"])!=(1,num_classes) or out["dtype"]!=np.float32:
        raise ValueError(f"TFLite input/output does not match the Flask model contract: {inp['shape']}, {out['shape']}")
    prob=np.empty((len(rows),num_classes),np.float32)
    start=time.perf_counter()
    for i,(path,_) in enumerate(rows):
        interpreter.set_tensor(inp["index"],decode_rgb(path)[None,...])
        interpreter.invoke()
        prob[i]=interpreter.get_tensor(out["index"])[0]
        if (i+1)%1000==0: print(f"TFLite evaluated {i+1:,}/{len(rows):,}",flush=True)
    if not np.isfinite(prob).all() or np.any(prob<0) or not np.allclose(prob.sum(axis=1),1,atol=.02):
        raise ValueError("TFLite model returned invalid probabilities.")
    return prob, (time.perf_counter()-start)*1000/len(rows)


def run(args):
    from training.prepare_data import source_directory, catalog_labels
    source=source_directory(args.source)
    labels,data=load_manifest(source,args.prepared,catalog_labels())
    print("Validated manifest:",{s:len(rows) for s,rows in data.items()},flush=True)
    if args.check_only:
        print("Manifest checks passed; no training was performed.")
        return
    if args.output.exists(): raise ValueError("Output directory exists. Use a new --output path to keep earlier runs.")
    if args.head_epochs<1 or args.fine_epochs<0 or args.batch_size<1 or args.threads<1:
        raise ValueError("Invalid training parameters.")
    import tensorflow as tf
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, log_loss
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    tf.config.threading.set_intra_op_parallelism_threads(args.threads)
    tf.config.threading.set_inter_op_parallelism_threads(args.threads)
    tf.keras.utils.set_random_seed(args.seed)
    gpus=tf.config.list_physical_devices("GPU")
    for gpu in gpus:
        try: tf.config.experimental.set_memory_growth(gpu,True)
        except RuntimeError: pass
    print("TensorFlow",tf.__version__,"GPU:",[gpu.name for gpu in gpus] or "None (CPU training may take many hours)",flush=True)
    args.output.mkdir(parents=True)
    (args.output/"run_config.json").write_text(json.dumps({"seed":args.seed,"head_epochs":args.head_epochs,"fine_epochs":args.fine_epochs,"batch_size":args.batch_size,"split_counts":{s:len(rows) for s,rows in data.items()}},indent=2),encoding="utf-8")
    train=make_dataset(tf,data["train"],args.batch_size,True,args.seed,args.threads)
    val=make_dataset(tf,data["val"],args.batch_size,False,args.seed,args.threads)
    weights=class_weights(data["train"],len(labels))
    model,backbone=model_builder(tf,len(labels))
    compile_model(tf,model,1e-3)
    head,head_loss=train_stage(tf,model,train,val,weights,args.output,"head",args.head_epochs)
    best=head
    if args.fine_epochs:
        model=tf.keras.models.load_model(head)
        backbone=next(layer for layer in model.layers if isinstance(layer,tf.keras.Model) and "mobilenet" in layer.name.lower())
        backbone.trainable=True
        for layer in backbone.layers[:-35]: layer.trainable=False
        for layer in backbone.layers:
            if isinstance(layer,tf.keras.layers.BatchNormalization): layer.trainable=False
        compile_model(tf,model,1e-5)
        fine,fine_loss=train_stage(tf,model,train,val,weights,args.output,"fine",args.fine_epochs)
        if fine_loss<head_loss: best=fine
    selected=tf.keras.models.load_model(best)
    export_dir=args.output/"deploy"
    export_dir.mkdir()
    tflite=export_dir/"plantguard.tflite"
    export_tflite(tf,selected,tflite)
    print("Evaluating exported model on validation data for score thresholds...",flush=True)
    val_probs,_=tflite_probabilities(tf,tflite,data["val"],len(labels))
    val_truth=np.array([y for _,y in data["val"]])
    threshold,margin,reached,val_select=choose_thresholds(val_probs,val_truth)
    print("Validation thresholds locked. Evaluating untouched test split...",flush=True)
    test_probs,ms=tflite_probabilities(tf,tflite,data["test"],len(labels))
    truth=np.array([y for _,y in data["test"]]); pred=test_probs.argmax(axis=1)
    stats={
        "model":"MobileNetV3Small","model_file":"plantguard.tflite","selected_checkpoint":best.name,
        "split_counts":{s:len(rows) for s,rows in data.items()},"num_classes":len(labels),
        "test_accuracy":float(accuracy_score(truth,pred)),"test_macro_f1":float(f1_score(truth,pred,average="macro",zero_division=0)),
        "test_weighted_f1":float(f1_score(truth,pred,average="weighted",zero_division=0)),
        "test_log_loss":float(log_loss(truth,test_probs,labels=list(range(len(labels))))),
        "confidence_threshold":threshold,"minimum_margin":margin,"validation_target_accepted_accuracy_met":reached,
        "validation_selective":val_select,"test_selective":quality_summary(test_probs,truth,threshold,margin),
        "model_bytes":tflite.stat().st_size,"local_ms_per_image_including_decode":ms,
        "limitations":"PlantVillage held-out grouped benchmark only. Confidence is a model score, not disease severity or a calibrated probability. Unknown images can be misclassified. Field-photo and non-leaf validation remain necessary."
    }
    manifest={"labels":labels,"input":"rgb_float_0_255","output":"probabilities","confidence_threshold":threshold,"minimum_margin":margin,
              "architecture":"MobileNetV3Small","evaluation":"PlantVillage test split"}
    cm=confusion_matrix(truth,pred,labels=list(range(len(labels))))
    np.savetxt(args.output/"confusion_matrix.csv",cm,fmt="%d",delimiter=",",header=",".join(str(i) for i in range(len(labels))),comments="")
    fig,ax=plt.subplots(figsize=(13,11))
    image=ax.imshow(cm,cmap="Greens");fig.colorbar(image,ax=ax);ax.set(title="Held-out PlantVillage test confusion matrix",xlabel="Predicted index",ylabel="Actual index")
    ax.set_xticks(range(len(labels)));ax.set_yticks(range(len(labels)));ax.tick_params(labelsize=7)
    fig.tight_layout();fig.savefig(args.output/"confusion_matrix.png",dpi=150);plt.close(fig)
    (args.output/"classification_report.json").write_text(json.dumps(classification_report(truth,pred,labels=list(range(len(labels))),target_names=labels,zero_division=0,output_dict=True),indent=2),encoding="utf-8")
    (args.output/"evaluation.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
    # Manifest is written only after the actual model is exported AND evaluated successfully.
    (export_dir/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    (export_dir/"evaluation.json").write_text(json.dumps(stats,indent=2),encoding="utf-8")
    print("\nTraining and TFLite evaluation complete.")
    print(json.dumps(stats,indent=2))
    print("Deploy artifacts:",export_dir)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=ROOT/"datasets"/"PlantVillage-Dataset")
    parser.add_argument("--prepared",type=Path,default=ROOT/"datasets"/"prepared")
    parser.add_argument("--output",type=Path,default=ROOT/"training"/"results"/"run_01")
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--head-epochs",type=int,default=6)
    parser.add_argument("--fine-epochs",type=int,default=4)
    parser.add_argument("--batch-size",type=int,default=16)
    parser.add_argument("--threads",type=int,default=2)
    parser.add_argument("--check-only",action="store_true",help="Validate manifest without installing TensorFlow or training.")
    run(parser.parse_args())

if __name__=="__main__":
    # Direct invocation /train_model.py should resolve project modules.
    sys.path.insert(0,str(ROOT))
    try: main()
    except (ValueError,OSError,RuntimeError,ImportError) as exc:
        print(f"Training stopped: {exc}",file=sys.stderr)
        sys.exit(1)
