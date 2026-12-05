# StartupStressTest
**Team THE BOYS · Clash of Commits · PS-FIN-02**

Can a startup afford to hold its price if a competitor offers a discount? Enter a business idea, review customer and competitor evidence, then compare how each response affects profit and cash over 12 months.

## Automated evaluation

From the extracted project root, install dependencies with `python -m pip install -r requirements.txt`, then run **`python -m pytest -q`**. The suite uses bundled data and simulated external-service responses. Live provider availability and browser microphone access require separate checks.

For a headless API run, start `python -m uvicorn api_server:app --app-dir application --host 127.0.0.1 --port 8000`. Send an HTTP POST to `/api/simulate` with `Content-Type: application/json` and body `{}`. The response includes three entries in `scenarios`, per-case annual revenue and profit, a monthly cash series, funding metrics, and ranked actions. Request and response schemas are available at `/openapi.json`.

| Requirement | Implementation and observable result |
| --- | --- |
| Analyze target customers and estimate demand | [Customer evidence](application/business_features.py) records segments, needs and evidence. [Demand forecasting](application/demand_training.py) backtests daily sales and applies the estimate to the simulator. |
| Estimate startup and operating costs | [Budget](application/planning.py) totals setup, monthly and per-unit expenses. [Market model](application/market_model.py) deducts setup once before month one. |
| Identify competitors and calculate pricing strategies | [Research](application/ollama_research.py) extracts competing offers and sources. [Pricing](application/planning.py) compares prices on shared demand draws and incorporates a sourced competitor median when available. |
| Forecast revenue, profitability and break-even timing | [Market model](application/market_model.py) calculates monthly results, first profitable month and setup payback. [API](application/api_server.py) returns these metrics under each scenario. |
| Modify demand, pricing, marketing expenditure, supply costs, competitor activity and capital | [Controls](application/business_features.py) and [competitor events](application/competitor_strategy.py) feed editable inputs to the simulator. |
| Compare best, realistic and worst cases interactively | [Scenario results](application/business_features.py) and [React dashboard](frontend/src/App.tsx) display comparable outcomes for the three cases. |
| Identify failure risks and resource bottlenecks | [Simulation results](application/business_features.py) show cash shortfalls and orders lost to capacity. |
| Recommend strategic decisions and stress-test the idea | [Response comparison](application/competitor_strategy.py) evaluates competitive moves and ranks actions. [Decision brief](application/validation_report.py) exports assumptions and results. |

## Run the demo on Windows

1. Extract the entire ZIP to a writable folder. Open the folder containing this README.
2. Double-click **RUN_DEMO.cmd**. Use Windows Python 3.13 or 3.14 with the Python launcher installed. The first launch creates a virtual environment and installs the dependencies, which requires internet access.
3. Choose **1** for the full simulator, forecasting, saved workspaces and report export. Open **http://127.0.0.1:8520/** when Streamlit is ready.
4. Choose **2** for the React dashboard, competitor research and Voice Advisor. Open **http://127.0.0.1:8000/** when the server is ready. You can run the launcher again in a second window to keep both interfaces open.
5. Keep the corresponding terminal open during the demo. Press Ctrl+C to stop its server.

## Three-minute jury walkthrough

| Time | What to show | What the judge can inspect |
| --- | --- | --- |
| 0:00–0:40 | Open **Simulator**, select **Custom startup**, and enter *AI inventory software for independent retailers*. Under **Customer and competitor evidence**, select **India-wide → Ready-to-run inventory demo** and click **Find competitors and draft a stress test**. | The bundled comparison identifies competitors and shows the sources behind their offers. This path runs offline after installation. |
| 0:40–1:30 | Expand **Simulate a competitor move**, load the demo scenario and click **Run 1,000 simulations**. | A founder can change the month, duration and assumed demand loss of a hypothetical competitor move. |
| 1:30–2:20 | Open **Competitor move and response comparison**. Compare holding price with a price cut, then show the three business scenarios and export the decision brief. | Which response keeps more runs funded, and what happens to profit? Survival is the share of simulated paths that stay funded throughout the year. |
| 2:20–3:00 | Open the React dashboard and its **Voice Advisor**. Type or say *Explain break-even and payback*. | The advisor explains the React dashboard's current run. This dashboard has its own inputs. Microphone input depends on browser support and permission. |

## Where to find things

| Location | Contents |
| --- | --- |
| [docs/FEATURE_GUIDE.md](docs/FEATURE_GUIDE.md) | Inputs, model assumptions, competitor evidence, forecast methods, optional live services and data credits |
| [docs/DEMO_WALKTHROUGH.txt](docs/DEMO_WALKTHROUGH.txt) | Repeatable walkthroughs for the cloud kitchen, competitor responses and applying a forecast |
| [application/](application/) | Python simulator, Streamlit screens, FastAPI backend and research integrations |
| [frontend/](frontend/) | React and TypeScript source in src; ready-to-serve dashboard in dist |
| [data/](data/) | Bundled daily demand series, inventory research evidence, macro snapshot and India inflation forecast |
| [models/Modelfile](models/Modelfile) | Configuration for the local Qwen-based startup analyst |
| [tests/](tests/) | Automated checks for simulation, demand forecasting, macro data, evidence and user workflows |

## Live research and voice

For a live India-wide example, use *Appointment booking software for independent salons* and target *Independent salon owners*. Start Ollama on the same machine and create the analyst once by running the following from the submission folder.

```powershell
ollama pull qwen2.5:3b
ollama create startup-analyst -f .\models\Modelfile
```

Set TAVILY_API_KEY or OLLAMA_API_KEY in the terminal that starts the app. Launch the app from that terminal. Choose **Live web search** in Streamlit, open a returned source, and check the vendor, offer and billing period before using a price. The research model drafts a hypothetical competitive move. The Python simulator calculates its effect on sales and cash. The React Voice Advisor uses rules and the active simulation results. Streamlit also has an optional Ollama chat mode.

## Manual launch and verification

From the submission folder, use the following PowerShell commands. If using an existing environment with these requirements, substitute its Python path.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

For the full simulator:

```powershell
.\.venv\Scripts\python.exe -m streamlit run application\app.py --server.address 127.0.0.1 --server.port 8520
```

For the React dashboard:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api_server:app --app-dir application --host 127.0.0.1 --port 8000
```

If a port is busy, choose another port in the command and open that port in the browser. The included React build runs without Node.js. To rebuild from source, run `npm ci` followed by `npm run build` inside frontend.
