# Examples

Six situations from a retail company, each built around one feature of
PySpokes. They are independent: read the ones that look like your problem.

| Example | Feature |
|---------|---------|
| [Order checks contributed by several teams](#order-checks-contributed-by-several-teams) | `get_spokes`, priority ordering |
| [A shared LLM gateway with local overrides](#a-shared-llm-gateway-with-local-overrides) | `priority`, `name` |
| [Report formats that depend on what is installed](#report-formats-that-depend-on-what-is-installed) | `get_spokes(raw=True)` |
| [Connectors that need credentials](#connectors-that-need-credentials) | `raw: true` |
| [A guardrail that must be present](#a-guardrail-that-must-be-present) | `required=True`, `pyspokes-cli check` in CI |
| [An audit trail for a batch run](#an-audit-trail-for-a-batch-run) | resolution tracking, `pyspokes-cli inventory` |

Every example follows the same split. A *core* package owns the interface and
has no spokes. Other packages implement it and ship a `spokes.yaml`. The
application imports the core package only.

## Order checks contributed by several teams

**Situation.** Every order placed on the web shop goes through a series of
checks before it is accepted. The payments team and the shipping team each own
some of them, in their own repositories, with their own release cycle. The
order service should run all the checks that are deployed, without a list to
maintain.

The interface lives in `shop_core`:

```python
# shop_core/orders.py
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class Order:
    id: str
    amount: float
    account_age_days: int
    billing_country: str
    shipping_country: str


class OrderCheck(ABC):
    """One check applied to every order before it is accepted."""

    @abstractmethod
    def review(self, order: Order) -> str | None:
        """Return why the order needs a manual review, or None."""
```

Each team declares its checks. Priority decides the order in which they run:

```yaml
# checks_payments/spokes.yaml
- path: checks.NewAccountCheck
  priority: 10

- path: checks.HighValueCheck
```

```yaml
# checks_shipping/spokes.yaml
- path: checks.CountryMismatchCheck
  priority: 5
```

The order service asks for all of them:

```python
from pyspokes import get_spokes
from shop_core.orders import Order, OrderCheck

order = Order("SO-1042", amount=2450.0, account_age_days=1, billing_country="FR", shipping_country="ES")

for check in get_spokes(OrderCheck, default=lambda: []):
    reason = check.review(order)
    if reason:
        print(f"{type(check).__name__}: {reason}")
```

```text
NewAccountCheck: account created 1 day(s) ago
CountryMismatchCheck: billed in FR, shipped to ES
HighValueCheck: amount 2,450 is above the review threshold
```

**What PySpokes brings.** A team adds a check by releasing its package. The
order service is not redeployed with new code, only with a new dependency.
`default=lambda: []` keeps the loop valid in an environment where no check is
installed.

## A shared LLM gateway with local overrides

**Situation.** A platform team provides a chat model for the whole company.
The catalog team, which writes product descriptions, must use a model hosted
on premises, and wants a cheaper one for summarising customer reviews.

The platform package owns the interface and a default implementation:

```yaml
# llm_platform/spokes.yaml
- path: chat.HostedChat
```

The catalog team's package adds two models. One outranks the platform default,
the other is reachable by name only when asked for:

```yaml
# catalog_llm/spokes.yaml
- path: models.OnPremChat
  priority: 10

- path: models.SmallChat
  name: reviews
```

The application lets configuration pick a name, and otherwise takes the best
model available:

```python
import os

from llm_platform.chat import ChatModel
from pyspokes import get_spoke

model = get_spoke(ChatModel, name=os.getenv("CHAT_MODEL"), required=True)
print(model.complete("Write a product description for a steel water bottle"))
```

With only `llm_platform` installed:

```text
$ python describe_product.py
[hosted model] Write a product description fo...
```

After installing `catalog_llm`, with no change to the script:

```text
$ python describe_product.py
[on-prem model] Write a product description fo...

$ CHAT_MODEL=reviews python describe_product.py
[small model] Write a product description fo...
```

**What PySpokes brings.** The platform ships a sensible default and never
needs to know who overrides it. A typo in `CHAT_MODEL` fails at startup with
`No spoke found for required type <class 'llm_platform.chat.ChatModel'> named 'legacy'.`
instead of silently falling back to another model.

## Report formats that depend on what is installed

**Situation.** Store managers export sales reports. CSV is always available.
Excel export pulls in a heavy dependency, so it is an optional package that
only some deployments install. The export menu should list exactly the formats
that work here.

Exporters describe themselves with class attributes:

```python
# reporting_core/exporters.py
class ReportExporter(ABC):
    """Write a report in one file format."""

    label: str
    extension: str

    @abstractmethod
    def export(self, rows: list[dict]) -> bytes: ...


class CsvExporter(ReportExporter):
    label = "CSV"
    extension = ".csv"
    ...
```

```yaml
# reporting_core/spokes.yaml
- path: exporters.CsvExporter
```

```yaml
# reporting_excel/spokes.yaml
- path: exporter.ExcelExporter
  priority: 5
```

To build the menu, the application asks for the classes rather than instances:

```python
from pyspokes import get_spokes
from reporting_core.exporters import ReportExporter

for exporter_class in get_spokes(ReportExporter, raw=True, default=lambda: []):
    print(f"{exporter_class.label} ({exporter_class.extension})")
```

```text
# reporting_core only         # with reporting_excel installed
CSV (.csv)                    Excel (.xlsx)
                              CSV (.csv)
```

The exporter is instantiated only once the user has chosen a format:

```python
chosen = next(c for c in get_spokes(ReportExporter, raw=True) if c.extension == ".csv")
data = chosen().export(rows)
```

**What PySpokes brings.** `raw=True` lists what is available without building
anything, so displaying the menu never pays for an exporter nobody picks. The
feature appears when the package is installed and disappears when it is not;
there is no flag to keep in sync.

## Connectors that need credentials

**Situation.** A data platform ingests sales from several systems. Each
connector is a package, and each needs connection details that only the
running application has. The hub cannot build these objects itself, because it
calls classes with no arguments.

The connector package declares its class as `raw`:

```python
# ingest_pos/connector.py
from ingest_core.connectors import SourceConnector


class PosConnector(SourceConnector):
    def __init__(self, store_url: str, api_key: str):
        self.store_url = store_url
        self.api_key = api_key

    def fetch(self, since: str) -> list[dict]:
        return [{"source": self.store_url, "since": since}]
```

```yaml
# ingest_pos/spokes.yaml
- path: connector.PosConnector
  name: pos
  raw: true
```

The application receives the class and constructs it:

```python
import os

from ingest_core.connectors import SourceConnector
from pyspokes import get_spoke

connector_class = get_spoke(SourceConnector, name="pos", required=True)
connector = connector_class(store_url="https://pos.example.com", api_key=os.environ["POS_API_KEY"])
print(connector.fetch(since="2026-11-01"))
```

```text
[{'source': 'https://pos.example.com', 'since': '2026-11-01'}]
```

**What PySpokes brings.** The package decides *which class* handles the
point-of-sale system; the application keeps control of *how it is configured*.
Because the spoke is declared `raw`, a caller that writes `raw=False` by
mistake gets a `SpokeRawMismatchError` rather than a failed constructor call
deep inside the hub.

## A guardrail that must be present

**Situation.** Customer-support messages are sent to an LLM. Company policy
says personal data must be removed first. The pipeline must not run at all in
an environment where no redactor is installed, and that must be caught before
deployment, not in production.

```python
# support_pipeline.py
from genai_core.guardrails import PiiRedactor
from pyspokes import get_spoke

redactor = get_spoke(PiiRedactor, required=True)


def prepare(message: str) -> str:
    return redactor.redact(message)
```

Without a redactor package, importing the module fails:

```text
pyspokes.exceptions.SpokeNotFoundError: No spoke found for required type <class 'genai_core.guardrails.PiiRedactor'>.
```

The same condition is visible before running anything:

```text
$ pyspokes-cli status support_pipeline.py
┏━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━┳━━━━━━━━┓
┃ Spoke type  ┃ Required ┃ Has default ┃ Name ┃ Status ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━╇━━━━━━━━┩
│ PiiRedactor │ True     │ False       │ N/A  │ error  │
└─────────────┴──────────┴─────────────┴──────┴────────┘
```

which makes it a one-line gate in CI, run after the production dependencies
are installed:

```bash
pyspokes-cli check src/ | jq -e '[.invocations[] | select(.status == "error")] | length == 0'
```

The command exits with status 1 while a required spoke is missing, and 0 once
`pii_redaction` is installed.

**What PySpokes brings.** "This component is mandatory" is stated in the code
that needs it, and verified against the real environment by a tool, instead of
being a line in a deployment checklist. Remember that `check` executes the
files it scans, so run it on your own code only.

## An audit trail for a batch run

**Situation.** A nightly job summarises customer reviews with an LLM. For
compliance, each run must record which redactor and which model were actually
used, since both depend on what was installed that night.

```python
# nightly.py
import json

from genai_core.guardrails import PiiRedactor
from llm_platform.chat import ChatModel
from pyspokes import get_resolutions, get_spoke, track_resolutions

track_resolutions()

redactor = get_spoke(PiiRedactor, required=True)
model = get_spoke(ChatModel, name="reviews", required=True)
model.complete(redactor.redact("Great bottle! Contact me at ada@example.com"))

audit = {
    requested.__name__: [
        {"implementation": f"{r.spoke_class.__module__}.{r.spoke_class.__qualname__}", "name": r.name, "default": r.used_default}
        for r in resolutions
    ]
    for requested, resolutions in get_resolutions().items()
}
print(json.dumps(audit, indent=2))
```

```json
{
  "PiiRedactor": [
    {
      "implementation": "pii_redaction.redactor.RegexRedactor",
      "name": null,
      "default": false
    }
  ],
  "ChatModel": [
    {
      "implementation": "catalog_llm.models.SmallChat",
      "name": "reviews",
      "default": false
    }
  ]
}
```

Storing the inventory next to it records everything that *could* have been
used:

```bash
pyspokes-cli inventory > run-$(date +%F)-inventory.json
```

**What PySpokes brings.** The answer to "which implementation ran?" comes from
the hub itself rather than from reading deployment manifests after the fact.
Tracking can also be switched on without touching the code, by setting
`PYSPOKES_TRACK_RESOLUTIONS=1`.
