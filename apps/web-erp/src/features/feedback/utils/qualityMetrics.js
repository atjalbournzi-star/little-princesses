// src/features/feedback/utils/qualityMetrics.js
// دوال احتساب مؤشرات الجودة والأداء والفلترة الزمنية (مطابقة 100% لعقد الخادم SSOT)

function filterItemsByTime(items, timeframe, dateField = 'date') {
  if (timeframe === 'all' || !items) return items || [];
  const now = new Date();
  const days = timeframe === '30d' ? 30 : timeframe === '90d' ? 90 : 365;
  const cutoff = new Date(now.getTime() - (days * 24 * 60 * 60 * 1000));

  return items.filter(item => {
    const dVal = item[dateField] || item['تاريخ_التقييم'] || item.record_date || item.Record_Date ||
                 item.feedback_date || item.inspection_date || item.defect_date || item.order_date ||
                 item.start_date || item.created_at;
    if (!dVal) return true;
    const d = new Date(dVal);
    return isNaN(d.getTime()) || d >= cutoff;
  });
}

function calculateQualityMetrics({
  timeOrders = [], timeFactory = [], timeFeedback = [], timeInspections = [],
  timeDefects = [], timeComplaints = [], timeReturns = [], timeExpenses = [],
  timePurchases = [], timeEvaluations = []
}) {
  const totalOrdersCount = timeOrders.length;
  const totalFactoryCount = timeFactory.length;
  const totalFeedbackCount = timeFeedback.length;
  const totalInspectionsCount = timeInspections.length;
  const totalDefectsCount = timeDefects.length;
  const totalComplaintsCount = timeComplaints.length;
  const totalReturnsCount = timeReturns.length;
  const totalEvalsCount = timeEvaluations.length;

  const passedInspections = timeInspections.filter(i => ['PASS', 'PASSED', 'ناجح'].includes(String(i.inspection_result || i.Inspection_Result || '').toUpperCase())).length;
  const firstPassYield = totalInspectionsCount > 0 ? ((passedInspections / totalInspectionsCount) * 100).toFixed(1) : null;
  const defectRate = totalInspectionsCount > 0 ? ((totalDefectsCount / totalInspectionsCount) * 100).toFixed(1) : null;

  let promoters = 0, passives = 0, detractors = 0, ratingSum = 0;
  timeFeedback.forEach(f => {
    const r = Number(f.rating || f.Rating || f['التقييم_العام'] || f.overall_satisfaction || 5);
    ratingSum += r;
    if (r >= 5) promoters++;
    else if (r >= 4) passives++;
    else detractors++;
  });

  const csat = totalFeedbackCount > 0 ? (ratingSum / totalFeedbackCount).toFixed(1) : null;
  const nps = totalFeedbackCount > 0 ? Math.round(((promoters - detractors) / totalFeedbackCount) * 100) : null;

  const reworkCost = timeDefects.reduce((sum, d) => sum + (parseFloat(d.rework_cost || d.Rework_Cost || d.cost || d.Cost) || 0), 0);
  const wasteCost = timeDefects.reduce((sum, d) => sum + (parseFloat(d.waste_cost || d.Waste_Cost) || 0), 0);
  const defectReturnCost = timeDefects.reduce((sum, d) => sum + (parseFloat(d.return_cost || d.Return_Cost) || 0), 0);
  const returnCost = timeReturns.reduce((sum, r) => sum + (parseFloat(r.refund_amount || r.Refund_Amount) || 0), 0);
  const replacementCost = timeReturns.reduce((sum, r) => sum + (parseFloat(r.replacement_cost || r.Replacement_Cost) || 0), 0);
  const compensationCost = timeComplaints.reduce((sum, c) => sum + (parseFloat(c.compensation_cost || c.Compensation_Cost) || 0), 0);
  const maintenanceExpenses = timeExpenses.filter(e => {
    const cat = String(e.exp_category || e.exp_type || '');
    const notes = String(e.notes || '');
    return cat.includes('صيانة') || notes.includes('صيانة') || notes.includes('تعديل') || notes.includes('ورشة') || notes.includes('AUTOMAINT');
  });
  const directMaintenance = maintenanceExpenses.reduce((sum, e) => sum + (parseFloat(e.amount) || 0), 0);

  const totalCOPQ = Number((reworkCost + wasteCost + defectReturnCost + returnCost + replacementCost + compensationCost).toFixed(2));
  const totalSalesRev = timeOrders.reduce((sum, o) => sum + (parseFloat(o.total_amount || o.total) || 0), 0);
  const copqPercentage = totalSalesRev > 0 ? ((totalCOPQ / totalSalesRev) * 100).toFixed(1) : '0.0';

  const supplierInspections = timeInspections.filter(i => {
    const type = String(i.production_stage || i.inspection_type || i.stage || '').toLowerCase();
    return type.includes('supplier') || type.includes('incoming') || type.includes('خامات') || type.includes('توريد');
  });
  const supplierEvals = timeEvaluations.filter(e => {
    const target = String(e.entity_type || e.target_type || e.evaluation_type || e.eval_type || '').toLowerCase();
    return target.includes('supplier') || target.includes('مورد');
  });

  const totalSupplierRecords = supplierInspections.length + supplierEvals.length;
  let supplierAcceptanceRate = null;
  if (totalSupplierRecords > 0) {
    const passedCount = supplierInspections.filter(i => ['PASS', 'PASSED', 'ناجح'].includes(String(i.inspection_result || i.Inspection_Result || '').toUpperCase())).length;
    const evalScoreSum = supplierEvals.reduce((sum, e) => sum + (e.percentage != null ? Number(e.percentage) : (Number(e.score || e.rating || 0) * 20)), 0);
    supplierAcceptanceRate = Number((((passedCount * 100) + evalScoreSum) / totalSupplierRecords).toFixed(1));
  }

  const prodScore = defectRate !== null ? Math.max(50, Math.min(100, Number((100 - (parseFloat(defectRate) * 3)).toFixed(1)))) : null;
  const custScore = csat !== null ? Math.max(50, Math.min(100, Number(((parseFloat(csat) / 5.0) * 100).toFixed(1)))) : null;
  const suppScore = supplierAcceptanceRate;

  const activeParts = [
    [prodScore, 0.45],
    [custScore, 0.35],
    [suppScore, 0.20],
  ].filter(([v]) => v !== null);
  const oqs = activeParts.length > 0
    ? Number((activeParts.reduce((s, [v, w]) => s + (v * w), 0) / activeParts.reduce((s, [, w]) => s + w, 0)).toFixed(1))
    : null;

  return {
    oqs, prodScore, reliabScore: null, custScore, suppScore, sizingFitScore: null,
    defectRate, firstPassYield, csat, nps, totalCOPQ, copqPercentage,
    totalOrdersCount, totalFactoryCount, totalFeedbackCount, totalInspectionsCount,
    totalDefectsCount, totalComplaintsCount, totalReturnsCount, totalEvalsCount, totalSupplierRecords,
    reworkCost, wasteCost, returnCost: returnCost + defectReturnCost, replacementCost, compensationCost, directMaintenance,
    rawDefects: timeDefects, rawInspections: timeInspections, rawFeedback: timeFeedback,
    rawComplaints: timeComplaints, rawReturns: timeReturns, rawEvaluations: timeEvaluations,
    rawMaintenanceExpenses: maintenanceExpenses
  };
}

export const qualityMetrics = {
  filterItemsByTime,
  calculateQualityMetrics
};

export default qualityMetrics;
