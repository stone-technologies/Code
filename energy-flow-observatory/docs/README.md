# Model documents

These documents describe the released Energy Flow Observatory from its saved analytical inputs through its numerical model and displayed results.

| Document | Coverage |
| --- | --- |
| [Model and algorithms](01-model-and-algorithms.md) | Network notation, capacity restrictions, ordered objectives, flow algorithms, numerical tolerances, and country allocation ranges |
| [Data and coverage](02-data-and-coverage.md) | Commodity definitions, barrels, reporting scope, country identifiers, missing quantities, historical matching, and the saved data format |
| [Sensitivity and interpretation](03-sensitivity-and-interpretation.md) | Shock metrics, severity curves, minimum cuts, route comparisons, headroom, graph views, and marginal analysis |
| [Validation and limits](04-validation-and-limits.md) | Independent linear-programming comparisons, error measures, predictive evaluation, model adjustment, and causal interpretation |
| [Worked examples and user guide](05-worked-examples-and-user-guide.md) | A network checked by hand, four country scenarios, controls, network views, the pair directory, and exports |
| [Software and reproduction](06-software-and-reproduction.md) | Repository structure, local use, numerical calls, reproduction commands, document builds, and hosting |

Start with the worked examples for an introduction. Read the model, data, and sensitivity documents for the mathematical specification. The validation document explains what the numerical comparisons establish and what remains to be tested empirically.

[Complete manual, PDF](../dist/docs/Energy_Flow_Observatory_Model_Manual.pdf) · [All documents, ZIP](../dist/docs/Energy_Flow_Observatory_Model_Documents.zip) · [Online documentation](https://energy-flow-observatory.kqureshi310430.chatgpt.site/docs/)

The snapshot is dated 24 November 2026. Scenarios can be reproduced from the saved analytical inputs. The repository does not include every raw Comtrade response or the complete upstream construction history. That boundary is documented in the data guide.
