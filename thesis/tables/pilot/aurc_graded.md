**AURC ↓, pilot-v2, graded risk**

| Judge, label | Model | Pos. | Full | A1 | A0 | A2 | A3 | A4 | A5 | M1 | M3 | M4 | XES | Oracle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Astra v3, correct | Qwen3.5-9B | 28 | 0.884 | 0.884 | 0.873 | 0.908 | **0.819** | 0.868 | 0.863 | 0.977 | 0.918 | 0.921 | 0.861 | 0.862 |
| Astra v3, correct | Gemma 4 12B | 56 | 0.781 | 0.781 | 0.773 | 0.721 | **0.705** | 0.773 | 0.794 | 0.852 | 0.786 | 0.779 | 0.765 | 0.778 |
| Astra v3, correct | EuroLLM-9B | 27 | 0.895 | 0.895 | 0.901 | **0.826** | 0.850 | 0.868 | 0.916 | 0.932 | 0.957 | 0.962 | 0.942 | 0.888 |
| Astra v3, correct_facts_only | Qwen3.5-9B | 56 | 0.761 | 0.761 | 0.762 | 0.804 | **0.685** | 0.732 | 0.753 | 0.789 | 0.753 | 0.762 | 0.715 | 0.743 |
| Astra v3, correct_facts_only | Gemma 4 12B | 78 | 0.679 | 0.679 | 0.659 | 0.610 | **0.585** | 0.689 | 0.708 | 0.773 | 0.681 | 0.709 | 0.636 | 0.640 |
| Astra v3, correct_facts_only | EuroLLM-9B | 49 | 0.783 | 0.783 | 0.787 | **0.719** | 0.773 | 0.786 | 0.793 | 0.807 | 0.843 | 0.853 | 0.842 | 0.779 |
| Sol v3, correct | Qwen3.5-9B | 42 | 0.844 | 0.844 | 0.827 | 0.874 | **0.765** | 0.828 | 0.829 | 0.940 | 0.865 | 0.856 | 0.821 | 0.825 |
| Sol v3, correct | Gemma 4 12B | 68 | 0.752 | 0.752 | 0.746 | 0.696 | **0.686** | 0.712 | 0.737 | 0.828 | 0.746 | 0.743 | 0.748 | 0.745 |
| Sol v3, correct | EuroLLM-9B | 29 | 0.880 | 0.880 | 0.886 | **0.815** | 0.836 | 0.860 | 0.905 | 0.972 | 0.973 | 0.977 | 0.947 | 0.877 |
| Sol v3, correct_facts_only | Qwen3.5-9B | 63 | 0.750 | 0.750 | 0.740 | 0.779 | **0.684** | 0.749 | 0.783 | 0.761 | 0.779 | 0.781 | 0.730 | 0.723 |
| Sol v3, correct_facts_only | Gemma 4 12B | 83 | 0.679 | 0.679 | 0.659 | 0.644 | **0.603** | 0.663 | 0.732 | 0.744 | 0.660 | 0.669 | 0.635 | 0.640 |
| Sol v3, correct_facts_only | EuroLLM-9B | 54 | 0.757 | 0.757 | 0.761 | **0.698** | 0.762 | 0.783 | 0.777 | 0.827 | 0.863 | 0.877 | 0.858 | 0.753 |

Risk = 1 − mean score of covered answers (extra); exact expectation over random order within tied scores; leave-one-question-out over the controlled scenarios; best method per row in bold (Oracle excluded); 'full' = risk at full coverage (random order).
