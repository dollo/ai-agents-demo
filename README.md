# AI Agents Demo

## requirements

### uv for dependency management
- installation link at https://docs.astral.sh/uv/getting-started/installation/
- run `$ uv sync` to create and activate a python virtual environment at `.venv` with the necessary requirements


### docker -> jaeger, phoenix
install docker to run jaeger and phoenix:
- jaeger: `docker run --rm --name jaeger -p 16686:16686 -p 4319:4317 -p 4318:4318 -p 5778:5778 -p 9411:9411 cr.jaegertracing.io/jaegertracing/jaeger:2.11.0`
- phoenix: `docker run --rm --name arizephoenix -p 6006:6006 -p 4317:4317 -i -t arizephoenix/phoenix:latest`

### ollama
local provider of LLM models at https://ollama.com/

## notebooks
find the notebooks in `notebooks/` folder:
- Langgraph demo: 01_tool_demo.ipynb
- Langgraph demo with jaeger monitoring: 02_tool_demo_ot_jaeger.ipynb
- Langgraph demo with phoenix monitoring: 03_tool_demo_oi_phoenix.ipynb
- Langgraph demo with phoenix evals: 04_tool_demo_eval_phoenix.ipynb
