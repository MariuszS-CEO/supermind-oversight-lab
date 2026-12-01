# Literature review (Phase 1, initial)

Every reference below was checked on 2026-12-01 by retrieving it: arXiv entries from their
arXiv abstract pages (title, authors, date), journal articles through Crossref metadata for
the DOI, and the web article by fetching the page. References that could not be confirmed
were left out (see the end of this file). Summaries describe each work only at the level of
its abstract; they are not substitutes for reading it.

This review is a starting point, not a systematic review. It is enough to show that IDT
and OIM overlap with established research, and it does **not** support any claim that they
are globally original.

## Initial references named in the directive

1. **Burns, C., Izmailov, P., Kirchner, J. H., Baker, B., Gao, L., et al. (2023).**
   *Weak-to-Strong Generalization: Eliciting Strong Capabilities With Weak Supervision.*
   arXiv:2312.09390. https://arxiv.org/abs/2312.09390
   Studies whether weaker supervisors can elicit the capabilities of stronger models; the
   empirical framing of supervising a more capable system. Relevant to IDT (evaluator
   capacity below system capability).

2. **Anthropic Alignment Science team (2025).** *Recommendations for Technical AI Safety
   Research Directions.* https://red.anthropic.com/2025/recommended-directions/
   A list of open technical safety research problems, including scalable oversight. The
   page does not show a byline or exact date in its text; the year is taken from the URL.

3. **Parasuraman, R., & Manzey, D. H. (2010).** *Complacency and Bias in Human Use of
   Automation: An Attentional Integration.* Human Factors, 52(3), 381–410.
   https://doi.org/10.1177/0018720810376055
   Integrates research on automation complacency and automation bias. Directly relevant to
   IDT and to the risk that AI reviewers make human overseers less vigilant.

## Additional references

4. **Lee, J. D., & See, K. A. (2004).** *Trust in Automation: Designing for Appropriate
   Reliance.* Human Factors, 46(1), 50–80. https://doi.org/10.1518/hfes.46.1.50_30392
   Appropriate reliance and calibrated trust in automation; a human-factors basis for
   Phase 3.

5. **Risko, E. F., & Gilbert, S. J. (2016).** *Cognitive Offloading.* Trends in Cognitive
   Sciences, 20(9), 676–688. https://doi.org/10.1016/j.tics.2016.07.002
   Why and when people offload cognitive work to external tools; relevant to the
   dependency side of IDT.

6. **Knight, J. C., & Leveson, N. G. (1986).** *An experimental evaluation of the
   assumption of independence in multiversion programming.* IEEE Transactions on Software
   Engineering, SE-12(1), 96–109. https://doi.org/10.1109/TSE.1986.6312924
   A classic test of whether independently developed program versions fail independently.
   The closest engineering precedent for OIM's concern that multiple AI reviewers may not
   be independent, and for the independence baseline used in the correlated-failure metric.

7. **Brier, G. W. (1950).** *Verification of forecasts expressed in terms of probability.*
   Monthly Weather Review, 78(1), 1–3.
   https://doi.org/10.1175/1520-0493(1950)078<0001:VOFEIT>2.0.CO;2
   Origin of the Brier score used for reviewer calibration.

8. **Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017).** *On Calibration of Modern
   Neural Networks.* arXiv:1706.04599. https://arxiv.org/abs/1706.04599
   Reliability diagrams and expected calibration error for neural networks.

9. **Irving, G., Christiano, P., & Amodei, D. (2018).** *AI safety via debate.*
   arXiv:1805.00899. https://arxiv.org/abs/1805.00899
   Debate between AI systems as an oversight mechanism; an alternative to the independent
   (non-interacting) reviewers used here.

10. **Bowman, S. R., Hyun, J., Perez, E., Chen, E., Pettit, C., et al. (2022).** *Measuring
    Progress on Scalable Oversight for Large Language Models.* arXiv:2211.03540.
    https://arxiv.org/abs/2211.03540
    An experimental design for scalable oversight using tasks where specialists succeed but
    unaided humans and current models fail. A methodological model for Phase 3.

11. **Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., et al. (2023).** *Judging
    LLM-as-a-Judge with MT-Bench and Chatbot Arena.* arXiv:2306.05685.
    https://arxiv.org/abs/2306.05685
    Reliability and biases of language models used as evaluators.

12. **Du, Y., Li, S., Torralba, A., Tenenbaum, J. B., & Mordatch, I. (2023).** *Improving
    Factuality and Reasoning in Language Models through Multiagent Debate.*
    arXiv:2305.14325. https://arxiv.org/abs/2305.14325
    Multiple model instances debating to improve answers; relevant to whether more model
    instances improve correctness (Conditions B and C).

13. **Panickssery, A., Bowman, S. R., & Feng, S. (2024).** *LLM Evaluators Recognize and
    Favor Their Own Generations.* arXiv:2404.13076. https://arxiv.org/abs/2404.13076
    Self-preference in model evaluators linked to self-recognition. A reason to expect
    same-model review (Condition B) to be biased when the reviewer resembles the generator.

14. **Kim, E., Garg, A., Peng, K., & Garg, N. (2025).** *Correlated Errors in Large Language
    Models.* arXiv:2506.07962. https://arxiv.org/abs/2506.07962
    Large-scale evidence that errors are substantially correlated across many models,
    including across architectures and providers for more accurate models, with effects on
    LLM-as-judge evaluation. Direct prior evidence for H1 and H4 and a strong reason not to
    equate model diversity with independence.

## Overlapping concepts and how this project relates

| Concept | Prior work above | Relation to IDT / OIM |
|---|---|---|
| Scalable oversight, weak-to-strong supervision | 1, 2, 10 | IDT restates the capability gap from the evaluator's side |
| Automation bias, complacency, appropriate reliance | 3, 4 | IDT's human component; Phase 3 should build on these designs |
| Cognitive offloading | 5 | Mechanism by which dependency grows |
| Common-mode failure, independence assumption | 6 | Core of OIM's independence concern; supplies the independence baseline |
| LLM-as-a-judge reliability, self-preference | 11, 13 | Conditions A-C are LLM-as-judge setups |
| Debate and multi-agent verification | 9, 12 | Alternatives to independent voting; possible Phase 2 conditions |
| Correlated model errors | 14 | Prior evidence on H1/H4 |
| Calibration | 7, 8 | Confidence metrics |

**Possible gap (to be tested, not asserted).** Much of the work above studies model
capability, evaluator bias or human reliance separately. A measurement framework that tracks
how much *independent* verification capacity an organisation retains as it adds AI layers —
combining evidence independence, error correlation and human intervention capacity — may be
less developed. Whether that is a real gap requires a systematic search, which has not yet
been done.

**Topics still to cover** in a later systematic review: ensemble diversity measures,
independent assurance and audit standards, epistemic independence in philosophy of science,
AI verification and formal methods, human-AI team decision accuracy.

## Omitted

- Littlewood & Miller on conceptual modelling of coincident failures in multiversion
  software: the DOI tried during verification resolved to a different paper, so the
  reference was left out until the correct record is confirmed.
