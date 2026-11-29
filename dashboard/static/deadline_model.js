/* View grouping only. Never calculates statutory deadlines or writes records. */
const CourtDeadlineView = {
  build(payload) {
    const actions=Object.values(payload.actions||{}).flat();
    if(payload.deadlines?.view?.version===1){
      const byId=new Map((payload.deadlines.all||[]).map(d=>[d.deadline_id,{...d,...d.view,action:actions.find(a=>d.view?.action_ids?.includes(a.action_id))}]));
      return Object.fromEntries(Object.entries(payload.deadlines.view.groups).map(([key,ids])=>[key,ids.map(id=>byId.get(id)).filter(Boolean)]));
    }
    const rows=(payload.deadlines?.all||[]).map(d=>{
      const action=actions.find(a=>(a.deadline_ids||[]).includes(d.deadline_id));
      const filed=['confirmed','presumed'].includes(d.filing_status);
      const responseRecorded=Boolean(action?.state==='needs_decision'&&action?.supporting_document_id)||(d.deadline_status==='response_received'&&(!d.calculation||d.control_status==='resolved'));
      const closed=(d.calculation?['resolved','superseded'].includes(d.control_status):['completed','closed','cancelled','canceled'].includes(d.deadline_status))||action?.queue_bucket==='completed';
      const needsCheck=d.calculation?Boolean(d.calculation.requires_rule||d.calculation.issues?.length):Boolean(d.needs_review)||d.filing_status!=='confirmed'||!d.filing_date||!d.control_date;
      const overdueEligible=d.calculation?.control_deadline_basis==='external_rule'||d.calculation?.control_deadline_basis==='internal_14_days';
      return {...d,action,filed,responseRecorded,closed,needsCheck,
        overdueEligible,
        filingUnverified:d.filing_status!=='confirmed'||!d.filing_date,
        partialResponse:d.deadline_status==='interim_response_received'||d.deadline_status==='partially_resolved_awaiting_formal_response'};
    });
    const filed=rows.filter(d=>d.filed);
    const waiting=filed.filter(d=>!d.responseRecorded&&!d.closed&&d.control_status!=='suspended');
    const unverified=waiting.filter(d=>d.calculation?d.calculation.requires_rule:d.filingUnverified);
    // Triage reasons only: never turn a source date or keyword into a legal rule.
    const missingDate=d=>d.calculation?!d.calculation.trigger_date:!d.filing_date;
    const calendarGap=d=>!missingDate(d)&&(d.calculation?.issues||[]).some(s=>/Календарь.*года.*не проверен|Календарь.*года.*ещё не проверен/.test(s));
    const sourceDateReview=d=>Boolean(d.calculation?.source_date_review_required);
    return {all:rows,filed,waiting,
      elapsed:waiting.filter(d=>d.overdueEligible&&d.control_status==='control_overdue'),
      soon:waiting.filter(d=>Number.isFinite(d.days_delta)&&d.days_delta>=0&&d.days_delta<=7),
      unverified,
      missingDates:unverified.filter(missingDate),
      sourceDateReview:unverified.filter(sourceDateReview),
      calendarReview:unverified.filter(calendarGap),
      missingRules:unverified.filter(d=>!missingDate(d)&&!sourceDateReview(d)&&!calendarGap(d)),
      automatic:rows.filter(d=>d.calculation?.origin==='automatic'),
      candidates:waiting.filter(d=>d.calculation?.response_candidate||d.action?.candidate_document_id),
      responses:filed.filter(d=>d.responseRecorded),
      review:filed.filter(d=>d.needsCheck)};
  }
};
if(typeof module!=='undefined')module.exports=CourtDeadlineView;
