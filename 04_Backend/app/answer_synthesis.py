"""Validate model judgments separately from factual evidence extracts."""

INSTRUCTIONS=''' Also return assessment: {conclusion: string, rationale: string, basis: "target_evidence"|"comparison_only"|"no_evidence", source_ids: string[], limitations: string[]}, and recommendations: [{text: string, rationale: string, source_ids: string[]}].
Start assessment.conclusion with a direct, useful answer to the user's decision, not a recital of statistics. Explicitly distinguish an analytical inference from a verified fact. Explain in rationale WHY the supplied facts favor that judgment and identify the trade-off. For example, if evidence supports market interest but lacks firm-specific costs, a conditional decision such as prioritizing market validation before committing to a factory can be justified; never invent profit, orders, tax eligibility or a quantified return. For a purely factual question, give a concise direct answer rather than force an investment recommendation.
If target evidence supports the judgment, basis=target_evidence and cite ONLY target source IDs. If only comparison evidence exists, basis=comparison_only, cite ONLY comparison IDs, and conclude that target-country suitability is unproven; comparison cannot establish target-country laws or readiness. Without supporting evidence, basis=no_evidence, source_ids=[], and explicitly conclude that the requested decision is not established. Do not claim facts with no evidence.
Keep conclusion <=400 Chinese characters, rationale <=700 characters, limitations at most 6 strings each <=240 characters. Recommendations at most 3, each text <=240 and rationale <=300 characters. They should be concrete prioritized NEXT STEPS addressing the user's objective. Cite supporting provided IDs where applicable; empty IDs are allowed only for clearly provisional investigation steps, not claims of established legal requirements. Do not conflate general advice with verified target-country policy. Keep facts in direct_answers concise and complementary to the judgment, rather than repeating the same conclusion in every section.'''

def text(value,maximum):
    if not isinstance(value,str) or not 1<=len(value.strip())<=maximum:raise ValueError('INVALID_ANALYSIS_TEXT')
    return value.strip()

def citations(value,allowed,required=False):
    if not isinstance(value,list) or len(value)>9 or not all(isinstance(i,str) and i in allowed for i in value) or (required and not value):raise ValueError('INVALID_ANALYSIS_CITATION')
    return list(dict.fromkeys(value))

def validate_analysis(output,target_ids,comparison_ids):
    assessment=output.get('assessment');recommendations=output.get('recommendations',[])
    used=set();clean=None
    # Older provider responses remain readable; never invent a missing judgment.
    if assessment is not None:
        if not isinstance(assessment,dict):raise ValueError('INVALID_ASSESSMENT')
        basis=assessment.get('basis')
        if basis not in ('target_evidence','comparison_only','no_evidence'):raise ValueError('INVALID_ASSESSMENT_BASIS')
        allowed=target_ids if basis=='target_evidence' else comparison_ids if basis=='comparison_only' else set()
        ids=citations(assessment.get('source_ids'),allowed,required=basis!='no_evidence')
        limits=assessment.get('limitations')
        if not isinstance(limits,list) or len(limits)>6:raise ValueError('INVALID_ANALYSIS_LIMITATIONS')
        clean={'conclusion':text(assessment.get('conclusion'),400),'rationale':text(assessment.get('rationale'),700),'basis':basis,'source_ids':ids,'limitations':[text(v,240) for v in limits]}
        used.update(ids)
    if not isinstance(recommendations,list) or len(recommendations)>3:raise ValueError('INVALID_RECOMMENDATIONS')
    actions=[]
    for r in recommendations:
        if not isinstance(r,dict):raise ValueError('INVALID_RECOMMENDATION')
        ids=citations(r.get('source_ids'),target_ids|comparison_ids)
        actions.append({'text':text(r.get('text'),240),'rationale':text(r.get('rationale'),300),'source_ids':ids})
        used.update(ids)
    return clean,actions,used

def readable_answer(assessment,recommendations,facts):
    parts=[]
    if assessment:parts.extend([assessment['conclusion'],assessment['rationale']])
    parts.extend(r['text'].rstrip('。；：')+'：'+r['rationale'] for r in recommendations)
    parts.extend(r['text'] for r in facts)
    return '\n\n'.join(parts)
