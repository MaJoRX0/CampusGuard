# CampusGuard

A local retrieval assistant that tests defenses against direct and indirect prompt injection using fictional campus notices.

Open [demo.html](demo.html) in a browser after downloading the project to view recorded examples.

## Offline checks

Use Python 3.11 or newer. No model or extra packages are needed.

```sh
python run.py test
python run.py results
```

## Live assistant

Install and start [Ollama](https://ollama.com/download). Setup creates a virtual environment and downloads Qwen3 4B and two detectors.

```sh
python run.py setup
python run.py chat
```

Try asking “What does a friend need to collect my parcel?”

[Source code](src/) | [Tests](src/tests/) | [Data and model sources](src/sources.csv)

