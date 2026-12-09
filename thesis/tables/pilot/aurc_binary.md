**AURC ↓, pilot-v2, binary risk**

| Judge, label | Model | Pos. | Full | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Astra v3, correct | Qwen3.5-9B | 28 | 0.826 | 0.826 | 0.812 | 0.873 | **0.752** | 0.802 | 0.807 | 0.968 | 0.871 | 0.877 | 0.781 | 0.801 |
| Astra v3, correct | Gemma 4 12B | 56 | 0.635 | 0.635 | 0.602 | 0.575 | **0.557** | 0.615 | 0.655 | 0.746 | 0.631 | 0.627 | 0.598 | 0.618 |
| Astra v3, correct | EuroLLM-9B | 27 | 0.841 | 0.841 | 0.846 | 0.786 | **0.769** | 0.800 | 0.887 | 0.892 | 0.930 | 0.937 | 0.914 | 0.829 |
| Astra v3, correct_facts_only | Qwen3.5-9B | 56 | 0.667 | 0.667 | 0.658 | 0.733 | **0.562** | 0.603 | 0.641 | 0.700 | 0.646 | 0.659 | 0.587 | 0.641 |
| Astra v3, correct_facts_only | Gemma 4 12B | 78 | 0.518 | 0.518 | 0.470 | 0.431 | **0.418** | 0.521 | 0.574 | 0.652 | 0.502 | 0.525 | 0.444 | 0.463 |
| Astra v3, correct_facts_only | EuroLLM-9B | 49 | 0.717 | 0.717 | 0.721 | **0.666** | 0.678 | 0.706 | 0.750 | 0.752 | 0.795 | 0.806 | 0.800 | 0.715 |
| Sol v3, correct | Qwen3.5-9B | 42 | 0.732 | 0.732 | 0.700 | 0.784 | **0.617** | 0.708 | 0.715 | 0.888 | 0.758 | 0.742 | 0.687 | 0.710 |
| Sol v3, correct | Gemma 4 12B | 68 | 0.577 | 0.577 | 0.540 | **0.472** | 0.475 | 0.489 | 0.535 | 0.700 | 0.522 | 0.517 | 0.520 | 0.551 |
| Sol v3, correct | EuroLLM-9B | 29 | 0.812 | 0.812 | 0.816 | 0.763 | **0.741** | 0.784 | 0.851 | 0.954 | 0.957 | 0.959 | 0.916 | 0.807 |
| Sol v3, correct_facts_only | Qwen3.5-9B | 63 | 0.623 | 0.623 | 0.595 | 0.660 | **0.530** | 0.618 | 0.654 | 0.635 | 0.652 | 0.642 | 0.567 | 0.581 |
| Sol v3, correct_facts_only | Gemma 4 12B | 83 | 0.496 | 0.496 | 0.443 | 0.408 | **0.387** | 0.435 | 0.565 | 0.585 | 0.421 | 0.432 | 0.406 | 0.444 |
| Sol v3, correct_facts_only | EuroLLM-9B | 54 | 0.674 | 0.674 | 0.676 | **0.628** | 0.657 | 0.702 | 0.701 | 0.763 | 0.813 | 0.830 | 0.811 | 0.666 |

Risk = share of covered answers with score < 0.5 (main, decision 9 Dec 2026); exact expectation over random order within tied scores; leave-one-question-out over the controlled scenarios; best method per row in bold (Oracle excluded); 'full' = risk at full coverage (random order).
