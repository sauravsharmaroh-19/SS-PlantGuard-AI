"""Require the installed model and smoke-test one held-out photo per class via Flask."""
from collections import Counter
from pathlib import Path
import random
import sys
from plantguard import create_app
from training.prepare_data import source_directory, catalog_labels
from training.train_model import load_manifest


def main():
    root=Path(__file__).resolve().parent
    app=create_app({'MODEL_REQUIRED':True})
    client=app.test_client()
    report=client.get('/api/evaluation').get_json()
    print('Model ready:',client.get('/health').get_json()['model_ready'])
    print('Evaluation available:',report['available'])
    if not report['available']:
        print('Install the matching evaluation.json from the Colab artifact ZIP.');return 1
    print(f"Final held-out accuracy: {report['evaluation']['test_accuracy']:.2%}")
    labels,data=load_manifest(source_directory(root/'datasets/PlantVillage-Dataset'),root/'datasets/prepared',catalog_labels())
    groups={i:[] for i in range(len(labels))}
    for path,index in data['test']: groups[index].append(path)
    rng=random.Random(42);counts=Counter()
    for index,paths in groups.items():
        path=Path(rng.choice(paths))
        with path.open('rb') as file:
            response=client.post('/api/scan',data={'image':(file,path.name)},content_type='multipart/form-data')
        result=response.get_json() or {}
        status=result.get('status','error')
        if response.status_code!=200 or status not in {'classified','uncertain','retake'}:status='error'
        counts[status]+=1
        predicted=(result.get('prediction') or {}).get('id')
        if status=='classified' and predicted==labels[index]:counts['correct_accepted']+=1
        print(f'{labels[index]} -> {predicted or status}')
    print('Smoke test:',dict(counts))
    print('This 38-image check is not a replacement for the full held-out benchmark.')
    return int(counts['error']>0 or counts['classified']==0)

if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,RuntimeError) as exc: sys.exit(f'Model check failed: {exc}')
