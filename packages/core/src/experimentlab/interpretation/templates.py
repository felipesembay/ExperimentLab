"""Locale templates. Wording follows docs/statistics/interpretation-rules.md.

Placeholders are filled only from fields of AnalysisResult / QualityReport.
"""

from experimentlab.contracts import PracticalSignificance, QualityStatus

TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "quality_invalid": (
            "Data-quality checks found critical problems; the result below is not confirmatory "
            "and must not be used for a ship decision."
        ),
        "quality_warning": "Data-quality checks raised warnings that should be reviewed first.",
        "quality_insufficient": (
            "Some validity checks could not run (missing design information); interpret with care."
        ),
        "estimate": "Estimate of the {estimand}: {estimate} ({level}% CI {lower} to {upper}).",
        "estimate_no_ci": "Estimate of the {estimand}: {estimate}.",
        "ci_only": "{level}% interval for {estimand}: {lower} to {upper} (point estimate {estimate}).",
        "relative": "Relative lift: {estimate} ({level}% CI {lower} to {upper}).",
        "p_value": (
            "If there were no true difference, a result at least this extreme would be expected in "
            "{p_pct} of repeated experiments ({p}, under the model assumptions)."
        ),
        "family_adjustment": (
            "{method} adjusted p-value: {p} for {size} comparisons ({error_rate}). "
            "Rejection uses the adjusted value; displayed intervals are pointwise."
        ),
        "p_undefined": "The test statistic is undefined for these data (see warnings).",
        "significant": "The difference is statistically significant at α = {alpha}.",
        "not_significant": (
            "The difference is not statistically significant at α = {alpha}. This is not evidence "
            "of no effect: the data are compatible with effects from {lower} to {upper}."
        ),
        "not_significant_no_ci": (
            "The difference is not statistically significant at α = {alpha}; this is not evidence "
            "of no effect."
        ),
        PracticalSignificance.SIGNIFICANT_AND_PRACTICAL.value: (
            "The whole interval lies beyond the practical threshold: the effect is both "
            "statistically and practically significant."
        ),
        PracticalSignificance.SIGNIFICANT_PRACTICAL_UNCERTAIN.value: (
            "The effect is statistically significant and the estimate reaches the practical "
            "threshold, but the interval still includes effects below it; practical relevance "
            "is uncertain."
        ),
        PracticalSignificance.SIGNIFICANT_NOT_PRACTICAL.value: (
            "The effect is statistically significant but its estimated size is below the "
            "practical threshold."
        ),
        PracticalSignificance.NO_PRACTICAL_EFFECT_SUPPORTED.value: (
            "The interval excludes effects as large as the practical threshold: any effect is "
            "likely too small to matter in practice."
        ),
        PracticalSignificance.INCONCLUSIVE.value: (
            "The result is inconclusive: the interval includes both no effect and effects of "
            "practical size. More data would be needed."
        ),
        PracticalSignificance.NOT_ASSESSED.value: "",
        "biz_ship_candidate": (
            "From a statistical standpoint the treatment is a candidate for rollout, subject to "
            "guardrail metrics and business review."
        ),
        "biz_harm": "The treatment appears to harm this metric; do not roll out on this basis.",
        "biz_small": (
            "The effect is real but likely too small to justify rollout costs on this metric alone."
        ),
        "biz_uncertain": (
            "The data support a positive effect, but it may be smaller than the minimum effect "
            "that matters; weigh costs and risks before rollout."
        ),
        "biz_no_effect": "Effects of practically relevant size are not supported by the data; rollout is not expected to move this metric meaningfully.",
        "biz_inconclusive": (
            "The experiment does not support a decision on this metric yet; do not report it "
            "as a success or a failure."
        ),
        "biz_blocked": "No business recommendation is possible until data-quality problems are resolved.",
        "biz_not_assessed": (
            "No practical threshold (MDE) was provided, so business relevance was not assessed."
        ),
        "exploratory": "This analysis does not match the pre-registered plan and is exploratory.",
    },
    "pt-BR": {
        "quality_invalid": (
            "As verificações de qualidade encontraram problemas críticos; o resultado abaixo não é "
            "confirmatório e não deve ser usado para decidir um lançamento."
        ),
        "quality_warning": "As verificações de qualidade emitiram alertas que devem ser revisados primeiro.",
        "quality_insufficient": (
            "Algumas verificações de validade não puderam ser executadas (faltam informações do "
            "desenho); interprete com cautela."
        ),
        "estimate": "Estimativa da {estimand}: {estimate} (IC de {level}% de {lower} a {upper}).",
        "estimate_no_ci": "Estimativa da {estimand}: {estimate}.",
        "ci_only": "Intervalo de {level}% para {estimand}: {lower} a {upper} (estimativa pontual {estimate}).",
        "relative": "Lift relativo: {estimate} (IC de {level}% de {lower} a {upper}).",
        "p_value": (
            "Se não houvesse diferença real, um resultado pelo menos tão extremo seria esperado em "
            "{p_pct} dos experimentos repetidos ({p}, sob as hipóteses do modelo)."
        ),
        "family_adjustment": (
            "p-valor ajustado por {method}: {p} para {size} comparações ({error_rate}). "
            "A rejeição usa o valor ajustado; os intervalos exibidos são pontuais."
        ),
        "p_undefined": "A estatística do teste é indefinida para estes dados (ver alertas).",
        "significant": "A diferença é estatisticamente significativa a α = {alpha}.",
        "not_significant": (
            "A diferença não é estatisticamente significativa a α = {alpha}. Isso não é evidência "
            "de ausência de efeito: os dados são compatíveis com efeitos de {lower} a {upper}."
        ),
        "not_significant_no_ci": (
            "A diferença não é estatisticamente significativa a α = {alpha}; isso não é evidência "
            "de ausência de efeito."
        ),
        PracticalSignificance.SIGNIFICANT_AND_PRACTICAL.value: (
            "Todo o intervalo está além do limiar prático: o efeito é estatística e praticamente "
            "significativo."
        ),
        PracticalSignificance.SIGNIFICANT_PRACTICAL_UNCERTAIN.value: (
            "O efeito é estatisticamente significativo e a estimativa atinge o limiar prático, mas "
            "o intervalo ainda inclui efeitos abaixo dele; a relevância prática é incerta."
        ),
        PracticalSignificance.SIGNIFICANT_NOT_PRACTICAL.value: (
            "O efeito é estatisticamente significativo, mas seu tamanho estimado está abaixo do "
            "limiar prático."
        ),
        PracticalSignificance.NO_PRACTICAL_EFFECT_SUPPORTED.value: (
            "O intervalo exclui efeitos do tamanho do limiar prático: qualquer efeito "
            "provavelmente é pequeno demais para importar na prática."
        ),
        PracticalSignificance.INCONCLUSIVE.value: (
            "O resultado é inconclusivo: o intervalo inclui tanto ausência de efeito quanto efeitos "
            "de tamanho prático. Seriam necessários mais dados."
        ),
        PracticalSignificance.NOT_ASSESSED.value: "",
        "biz_ship_candidate": (
            "Do ponto de vista estatístico, o tratamento é candidato a lançamento, sujeito às "
            "métricas de guardrail e à avaliação de negócio."
        ),
        "biz_harm": "O tratamento parece prejudicar esta métrica; não lance com base nisso.",
        "biz_small": (
            "O efeito é real, mas provavelmente pequeno demais para justificar os custos de "
            "lançamento apenas por esta métrica."
        ),
        "biz_uncertain": (
            "Os dados sustentam um efeito positivo, mas ele pode ser menor que o efeito mínimo "
            "relevante; pondere custos e riscos antes de lançar."
        ),
        "biz_no_effect": "Os dados não sustentam efeitos de tamanho praticamente relevante; não se espera que o lançamento mova esta métrica de forma significativa.",
        "biz_inconclusive": (
            "O experimento ainda não sustenta uma decisão sobre esta métrica; não o reporte como "
            "sucesso nem como fracasso."
        ),
        "biz_blocked": (
            "Nenhuma recomendação de negócio é possível até que os problemas de qualidade sejam resolvidos."
        ),
        "biz_not_assessed": (
            "Nenhum limiar prático (MDE) foi informado, então a relevância de negócio não foi avaliada."
        ),
        "exploratory": "Esta análise não corresponde ao plano pré-registrado e é exploratória.",
    },
}

QUALITY_KEY = {
    QualityStatus.INVALID: "quality_invalid",
    QualityStatus.WARNING: "quality_warning",
    QualityStatus.INSUFFICIENT_INFORMATION: "quality_insufficient",
}

SUPPORTED_LOCALES = tuple(TEMPLATES)

# Short estimand phrases per method (fallback: AnalysisResult.estimand, English).
ESTIMANDS: dict[str, dict[str, str]] = {
    "two_proportion_ztest": {
        "en": "difference in proportions (treatment − control)",
        "pt-BR": "diferença de proporções (tratamento − controle)",
    },
    "fisher_exact": {
        "en": "odds ratio (treatment vs control)",
        "pt-BR": "razão de chances (tratamento vs controle)",
    },
    "logistic_regression": {
        "en": "odds ratio (treatment vs control)",
        "pt-BR": "razão de chances (tratamento vs controle)",
    },
    "welch_t": {
        "en": "difference in means (treatment − control)",
        "pt-BR": "diferença de médias (tratamento − controle)",
    },
    "student_t": {
        "en": "difference in means (treatment − control)",
        "pt-BR": "diferença de médias (tratamento − controle)",
    },
    "mann_whitney_u": {
        "en": "location shift (Hodges–Lehmann, treatment − control)",
        "pt-BR": "deslocamento de posição (Hodges–Lehmann, tratamento − controle)",
    },
    "bootstrap_mean_difference": {
        "en": "difference in means (treatment − control)",
        "pt-BR": "diferença de médias (tratamento − controle)",
    },
    "bootstrap_relative_lift": {
        "en": "relative lift in means",
        "pt-BR": "lift relativo das médias",
    },
    "bootstrap_median_difference": {
        "en": "difference in medians (treatment − control)",
        "pt-BR": "diferença de medianas (tratamento − controle)",
    },
}
