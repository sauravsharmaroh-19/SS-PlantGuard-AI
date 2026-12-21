"""Read metrics from the user's evaluated model bundle, never from constants."""
import json
import math


def load_evaluation(directory, model):
    if not model.ready:
        return None
    try:
        report = json.loads((directory / 'evaluation.json').read_text(encoding='utf-8'))
        if report['model_file'] != 'plantguard.tflite' or report['num_classes'] != len(model.labels):
            return None
        if report['model_bytes'] != (directory / 'plantguard.tflite').stat().st_size:
            return None
        if not math.isclose(report['confidence_threshold'], model.threshold) or not math.isclose(report['minimum_margin'], model.margin):
            return None
        def ratio(value):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError('Invalid ratio')
            return float(value)
        def count(value):
            if type(value) is not int or value <= 0:
                raise ValueError('Invalid count')
            return value
        splits = {key: count(report['split_counts'][key]) for key in ('train', 'val', 'test')}
        selected = report['test_selective']
        accepted = selected['accepted']
        if type(accepted) is not int or not 0 <= accepted <= splits['test']:
            return None
        coverage = ratio(selected['coverage'])
        if not math.isclose(coverage, accepted/splits['test'], abs_tol=1e-6):
            return None
        accepted_accuracy = ratio(selected['accepted_accuracy']) if accepted else None
        speed = float(report['local_ms_per_image_including_decode'])
        if not math.isfinite(speed) or speed <= 0:
            return None
        return dict(test_accuracy=ratio(report['test_accuracy']), validation_accuracy=ratio(report['validation_accuracy']) if 'validation_accuracy' in report else None,
                    test_macro_f1=ratio(report['test_macro_f1']), test_weighted_f1=ratio(report['test_weighted_f1']),
                    coverage=coverage, accepted_accuracy=accepted_accuracy, accepted=accepted,
                    split_counts=splits, model_bytes=report['model_bytes'], inference_ms=speed,
                    benchmark='PlantVillage held-out test split', architecture=str(report['model']),
                    limitations='Controlled dataset benchmark, not field-photo accuracy. Confidence is a score, not severity.')
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return None
