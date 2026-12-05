# Feature guide

See the top-level README for setup and launch commands.

## Three-minute demo

- **0:00–0:30** — Introduce the cloud kitchen and enter or load its assumptions.
  Explain that each simulation uses a different sequence of monthly demand.
- **0:30–1:15** — Run the default Cloud kitchen preset. Show 35.0% survival,
  the cash chart, and the additional INR 72,840 needed for 90% simulated survival.
- **1:15–2:00** — Show the price comparison and state that it holds demand
  constant. Then show that adding INR 75,000 as owner cash gives 90.9% survival
  while borrowing the same amount under the demo terms gives 65.1%.
- **2:00–2:35** — Show the verdict. Explain why more cash buys time while the
  typical month still loses INR 18,000.
- **2:35–3:00** — Ask the advisor how many orders are needed to break even.
  Show the answer, 539 orders per month, and close with which assumption
  you would validate before spending money.

## Market simulation

Choose a business preset and enter equipment, deposits, permits and other launch costs.
The model deducts these costs once before month one. In Customer and competitor evidence,
record pilot sales and operating days or import a date-and-quantity CSV including
zero-sales days. Enter comparable offers in INR with a source and a matching selling unit.
Select the pilot demand or the competitor median to apply it to the model.
### Startup competitor research

In **Business assumptions**, describe the startup idea and choose **Custom startup**
to start from editable generic assumptions. Open **Customer and competitor evidence**.
Choose **India-wide** or enter a **Target location** and choose **Specific state or city**.
Enter the customer segment. The search uses the startup idea, customers and selected market.
The two web search buttons work without an API key. **Find startup competitors with
Gemini** compares products, features, markets served and public prices inside the app
with cited sources. It requires `GEMINI_API_KEY`, internet access, and a paid Gemini API
plan for search on the default model. Set `GEMINI_SEARCH_MODEL` to use another
search-capable Gemini model.

Open a source and confirm the exact plan, billing period and price before entering it
under **Compare prices for the simulator**. Enter India as the locality for an India-wide
offer. Use the same selling unit across offers, such as a monthly subscription. Once
eligible offers are entered, select **Use the sourced competitor median as selling price**
and run the simulator again.

For a physical business, enable **Look for nearby businesses (optional)**. Under
**Find competitor leads**, choose a category and search around a public map
location. The offline Kelambakkam sample works without internet. Open each map
source and verify an offer and its price before adding it to the benchmark.
Set `GEOAPIFY_API_KEY` in the terminal that launches the app to enable Geoapify
as a live lookup option. An alternate compatible Overpass provider can be set
with `STARTUP_OVERPASS_URL`.

For a business with no sales, open **Estimate demand before you have sales**.
Enter quiet, typical, and busy sales per day plus operating days per month.
**Use these monthly demand estimates** copies the calculated range into the
simulator and switches off the pilot-demand override. The estimates are editable.

Edit the three cases in Market assumptions and scenarios, then run 1,000 simulations.
Each case uses the same demand draws. Revenue, profit and payback summarize the average
path. Survival counts runs that stay funded in every month. Capacity limits fulfilled
orders and marketing spend affects both demand and monthly costs. The monthly forecast
shows average sales and whole units required to break even, using that month's
unit costs, fixed costs and marketing spend. Action comparisons
use the same inputs as the realistic case and show simulated changes in profit and survival.

Use the sidebar to create, save and compare business workspaces. Their data stays in
businesses.sqlite3 alongside the app. Explore CPI, USD/INR and Brent forecasts to inspect
sources, observation dates and backtest error. Refresh public macro data requires internet.
The India CPI refresh uses the linked national index from IndiaInflation.com,
based on MoSPI data. USD/INR and Brent are refreshed from FRED.
The London inflation comparison uses the three forecast rows supplied for the demo.
The built-in advisor works offline. The optional Ollama advisor explains the last
completed simulation through a model running on the same laptop.

### Startup validation and decision brief

- **Estimate costs from a budget** lets you itemize launch costs, monthly
  overhead and per-unit costs. These totals feed the model when the budget
  breakdown is enabled. With a Gemini key, draft an editable budget from the idea
  and market. Review AI estimates against quotes.
- **Estimate demand from customer reach** converts monthly reach, purchase
  conversion and units per buyer into quiet, typical and busy sales assumptions.
  Apply the range or use the existing pilot and historical sales options.
- **Compare pricing strategies** simulates the realistic price, three price
  changes and the sourced competitor median when available. Compare realized
  sales, revenue, profit, break-even volume and survival on common demand paths.
- **Export decision brief** downloads the assumptions, three cases, pricing
  recommendation, risk response and available evidence as Markdown. Download
  the scenario results as CSV for a spreadsheet.
- **Ready-to-run inventory demo** loads a curated comparison using three bundled
  company sources. Use the idea **AI inventory software for independent retailers**
  and the market **India-wide** to load the competitor scenario. This mode works
  without Ollama, internet, or an API key after the app dependencies are installed.

### Local Ollama competitor research

Install and start Ollama. From the folder containing `Modelfile`, run:

    ollama pull qwen2.5:3b
    ollama create startup-analyst -f Modelfile

The custom model uses Qwen2.5 with a startup research prompt and structured
output. The package includes the configuration and source excerpts. It does not
include model weights or fine-tune the base model.

Under **Customer and competitor evidence → Research competitors and draft a scenario**,
choose **Live web search** or the
**Bundled inventory sample**, then click **Find competitors and draft a stress
test**. Live mode needs internet access and a key for Tavily or Ollama web search.
The configured web search service receives the search query. Ollama
analyzes the returned snippets on the same machine at port 11434.

The sample runs without a search key after the model is installed. Use
**AI inventory software for independent retailers** as the idea and **India-wide**
as the market. The bundled sample has three company sources. It is a snapshot,
so review the linked pages for current plans.

Use **Use Ollama's suggested scenario** under **Simulate a competitor move**
to load the researched rival, a hypothetical move, and editable stress
assumptions. The starting example applies a 15 percentage-point demand loss
in months 4–6. This is a scenario assumption. Use pilot, survey, or historical
sales evidence to refine it. Review billing units and source conditions before
selecting any extracted price for the simulator benchmark.

For automatic discovery with Tavily, get a key at https://app.tavily.com/
and set `TAVILY_API_KEY` in the shell that starts Streamlit. The app uses Tavily
when that key is present and uses Ollama's hosted search otherwise. The
configured search provider receives the search query. Competitor analysis
continues to run through the local `startup-analyst` model. The price line
includes a source when a public offer can be supported with a quote.

To check live research on a new idea, enter **Appointment booking software for
independent salons**, select **Custom startup**, and use **Independent salon
owners** as the target customers and **India-wide** as the market. Choose
**Live web search** and compare the returned offers with their original
vendor pages. [SalonWings](https://salonwings.com/pricing) and
[Invoay](https://invoay.com/salon-billing-software/) are example references.
Their billing periods and features differ, so review the terms before
using either price as a benchmark.

### Simulate a competitor move

After collecting competitor evidence, open **Simulate a competitor move** and
enable the stress test. Pick a competitor from your evidence or type a name.
Choose the move, its start month, duration, and estimated additional demand
loss in percentage points. These inputs define a stress scenario.

Use **Run 1,000 simulations** and open **Competitor move and response comparison**
in the results. The app applies the move only during the selected months and
compares the realistic baseline, holding price and spend, lowering your price,
increasing marketing, and improving the offer. The latter three responses affect
your price through elasticity, your marketing spend and estimated acquisition,
or your assumed demand recovery and incremental cost, respectively. All scenarios
use the same demand draws and report sales, profit, cash, runway, and survival.
The suggested response ranks survival first, then profit.

### Local advisor setup

Install [Ollama for Windows](https://ollama.com/download/windows) and open it,
then run `ollama pull qwen2.5:1.5b` in PowerShell. Run a simulation and choose
**Ollama** in **Ask the advisor**. Pick an installed model and ask a question.
Use **Refresh local models** after starting Ollama or downloading a model.
If the model is unavailable, chat displays an answer labeled **Built-in advisor**.

## Research CSV formats

- Customer evidence uses customer, need, evidence type, source and notes.
  The notes can capture sample sizes and what participants said.
- Competitor offers use competitor, offer, locality, selling unit, price,
  currency and source. The benchmark uses sourced offers in the selected market, with the same selling unit and INR currency.
- Sales uses date and quantity. Include dates with zero sales and use a record id
  column to distinguish otherwise identical transactions on the same day.
  The pilot projects observed sales per operating day into the planned month.

### Train a demand forecast

Open **Train and backtest a demand forecast** in the dashboard. Select a public sample
or upload a date,quantity CSV containing at least 84 consecutive calendar days.
The forecast trains a ridge regression on recent demand and weekday features. It
selects the projection method on an earlier validation period and evaluates both
methods on the final 20% of dates. The reported errors are one-day-ahead errors,
with prior actual observations available. The 28-day projection recursively uses
earlier forecasts after the last observed date.

Click **Apply forecast to simulation** to fill quiet, typical and busy sales.
The app multiplies the forecast's daily average by 30. Quiet and busy scenarios
subtract or add 30 times the selected model's held-out daily mean absolute
error. The range is a sensitivity assumption. The app records the dataset,
method and forecast dates with the workspace and decision brief when the
forecast inputs are used. Public sample data is labeled in both places.

Public data in demand_samples.json are daily aggregates shared under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/).

- Chen, D. (2015). Online Retail. UCI Machine Learning Repository.
  https://doi.org/10.24432/C5BW33. Daily gross units, excluding cancelled invoices
  and nonpositive quantities. No-transaction dates are zero and the final partial
  date is excluded.
- Fanaee-T, H. (2013). Bike Sharing Dataset. UCI Machine Learning Repository.
  https://doi.org/10.24432/C5W894. Capital Bikeshare daily rental totals.
- Sathishkumar, V. E., Park, J., and Cho, Y. (2020). Seoul Bike Sharing Demand.
  UCI Machine Learning Repository. https://doi.org/10.24432/C5F62R.
  Hourly rental counts summed by date.

The sample builder can regenerate these aggregates using the original UCI archives
named retail.zip, bike.zip, and seoul.zip. Install openpyxl for the retail workbook.
The app runs directly from the included aggregates.

