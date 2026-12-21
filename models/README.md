# Model artifacts (not included on Day 1)
Later place plantguard.tflite and manifest.json here. The runtime adapter expects
a single float32 RGB [1,224,224,3] input in 0..255, and a single float32 [1,38]
probability output. Preprocessing must be part of the exported model.
The manifest must have ordered labels (exact training class IDs), input
"rgb_float_0_255", output "probabilities", confidence_threshold and optional
minimum_margin. Calibrate those thresholds with validation data. No fabricated
manifest or weights are included. Install an appropriate runtime first.
