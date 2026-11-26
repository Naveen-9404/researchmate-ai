import { jsPDF } from 'jspdf';

/**
 * Generates and downloads a clean, beautifully formatted PDF report
 * containing the structured research insights for an academic paper.
 *
 * @param {Object} paper - The paper object containing metadata.
 * @param {Object} summary - The extracted structured summary object.
 */
export function exportStructuredSummaryToPdf(paper, summary) {
  if (!paper || !summary) {
    throw new Error('Paper and structured summary are required for PDF export.');
  }

  const doc = new jsPDF({
    orientation: 'portrait',
    unit: 'pt',
    format: 'a4',
  });

  const pageWidth = doc.internal.pageSize.getWidth();
  const pageHeight = doc.internal.pageSize.getHeight();
  const marginLeft = 40;
  const marginRight = 40;
  const marginTop = 45;
  const marginBottom = 45;
  const contentWidth = pageWidth - marginLeft - marginRight;
  const maxY = pageHeight - marginBottom;

  let cursorY = marginTop;

  // Helper to append wrapped text, handling automatic page breaks
  function addWrappedText(text, fontSize = 9.5, fontStyle = 'normal', color = [30, 41, 59], lineHeight = 13.5, indent = 0) {
    if (!text) return;
    doc.setFontSize(fontSize);
    doc.setFont('helvetica', fontStyle);
    doc.setTextColor(...color);

    const lines = doc.splitTextToSize(String(text), contentWidth - indent);
    for (const line of lines) {
      if (cursorY + lineHeight > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }
      doc.text(line, marginLeft + indent, cursorY);
      cursorY += lineHeight;
    }
  }

  // Helper for section headings with accent indicator
  function addSectionHeader(title, accentColor = [67, 56, 202]) {
    // Ensure room for header + at least 3 lines of text
    if (cursorY + 45 > maxY) {
      doc.addPage();
      cursorY = marginTop;
    } else {
      cursorY += 10;
    }

    // Section accent vertical bar
    doc.setFillColor(...accentColor);
    doc.rect(marginLeft, cursorY - 10, 3.5, 13, 'F');

    // Section heading text
    doc.setFontSize(10.5);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(...accentColor);
    doc.text(title.toUpperCase(), marginLeft + 9, cursorY);
    cursorY += 5;

    // Subtle divider
    doc.setDrawColor(226, 232, 240);
    doc.setLineWidth(0.5);
    doc.line(marginLeft, cursorY, marginLeft + contentWidth, cursorY);
    cursorY += 11;
  }

  // Helper for bullet list items
  function addBulletItem(bulletChar, text, bulletColor = [79, 70, 229]) {
    if (!text) return;
    const bulletIndent = 14;
    const lineHeight = 13;

    doc.setFontSize(9);
    doc.setFont('helvetica', 'normal');

    const lines = doc.splitTextToSize(String(text), contentWidth - bulletIndent);
    for (let i = 0; i < lines.length; i++) {
      if (cursorY + lineHeight > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }
      if (i === 0) {
        doc.setFont('helvetica', 'bold');
        doc.setTextColor(...bulletColor);
        doc.text(bulletChar, marginLeft + 2, cursorY);
        doc.setFont('helvetica', 'normal');
      }
      doc.setTextColor(51, 65, 85);
      doc.text(lines[i], marginLeft + bulletIndent, cursorY);
      cursorY += lineHeight;
    }
    cursorY += 3; // spacing between list items
  }

  // ==========================================
  // TOP BRANDING BANNER
  // ==========================================
  doc.setFillColor(15, 23, 42); // slate-900
  doc.rect(0, 0, pageWidth, 42, 'F');

  // Vibrant accent stripe below banner
  doc.setFillColor(99, 102, 241); // indigo-500
  doc.rect(0, 42, pageWidth, 2.5, 'F');

  doc.setFontSize(11);
  doc.setFont('helvetica', 'bold');
  doc.setTextColor(255, 255, 255);
  doc.text('RESEARCHMATE AI', marginLeft, 26);

  doc.setFontSize(8.5);
  doc.setFont('helvetica', 'normal');
  doc.setTextColor(199, 210, 254); // indigo-200
  doc.text('Structured Research Synthesis & Insights Report', marginLeft + 122, 26);

  const exportDate = new Date().toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
  doc.setTextColor(148, 163, 184); // slate-400
  doc.text(`Generated: ${exportDate}`, pageWidth - marginRight, 26, { align: 'right' });

  cursorY = 64;

  // ==========================================
  // PAPER TITLE & METADATA CARD
  // ==========================================
  // Paper Title
  const paperTitle = paper.title || 'Untitled Academic Paper';
  doc.setFontSize(14);
  doc.setFont('helvetica', 'bold');
  doc.setTextColor(15, 23, 42); // slate-900

  const titleLines = doc.splitTextToSize(paperTitle, contentWidth);
  for (const line of titleLines) {
    if (cursorY + 18 > maxY) {
      doc.addPage();
      cursorY = marginTop;
    }
    doc.text(line, marginLeft, cursorY);
    cursorY += 17;
  }
  cursorY += 4;

  // Metadata Card Box
  const authorStr = Array.isArray(paper.authors) && paper.authors.length > 0
    ? paper.authors.join(', ')
    : typeof paper.authors === 'string' && paper.authors.trim()
    ? paper.authors
    : 'Unknown Authors';

  const metaItems = [
    `Authors: ${authorStr}`,
    paper.year ? `Publication Year: ${paper.year}` : null,
    paper.source ? `Source: ${paper.source === 'discovery' ? 'Discovered (OpenAlex)' : 'Uploaded Document'}` : null,
    paper.page_count ? `Pages: ${paper.page_count}` : null,
    paper.chunk_count > 0 ? `Vector Chunks: ${paper.chunk_count}` : null,
  ].filter(Boolean);

  const metaText = metaItems.join('  •  ');
  const metaLines = doc.splitTextToSize(metaText, contentWidth - 16);
  const metaBoxHeight = metaLines.length * 12 + 12;

  if (cursorY + metaBoxHeight > maxY) {
    doc.addPage();
    cursorY = marginTop;
  }

  // Draw light card for metadata
  doc.setFillColor(248, 250, 252); // slate-50
  doc.setDrawColor(226, 232, 240); // slate-200
  doc.roundedRect(marginLeft, cursorY, contentWidth, metaBoxHeight, 4, 4, 'FD');

  doc.setFontSize(8.5);
  doc.setFont('helvetica', 'normal');
  doc.setTextColor(71, 85, 105); // slate-600

  let metaCursorY = cursorY + 11;
  for (const line of metaLines) {
    doc.text(line, marginLeft + 8, metaCursorY);
    metaCursorY += 12;
  }

  cursorY += metaBoxHeight + 6;

  // ==========================================
  // 1. EXECUTIVE SUMMARY
  // ==========================================
  if (summary.executive_summary) {
    addSectionHeader('Executive Summary', [67, 56, 202]); // indigo
    addWrappedText(summary.executive_summary, 9.5, 'normal', [30, 41, 59], 13.5);
  }

  // ==========================================
  // ALIGNMENT TO TARGET PROJECT
  // ==========================================
  if (summary.project_alignment) {
    addSectionHeader('Alignment to Target Project', [109, 40, 217]); // violet
    if (summary.project_alignment.relevance_to_project) {
      addWrappedText(summary.project_alignment.relevance_to_project, 9.5, 'normal', [30, 41, 59], 13.5);
      cursorY += 4;
    }
    if (Array.isArray(summary.project_alignment.applicable_techniques) && summary.project_alignment.applicable_techniques.length > 0) {
      addWrappedText('Applicable Techniques & Mechanisms:', 9, 'bold', [109, 40, 217], 13);
      for (const tech of summary.project_alignment.applicable_techniques) {
        addBulletItem('•', tech, [109, 40, 217]);
      }
    }
    if (summary.project_alignment.architectural_strengths) {
      addWrappedText(`Key Architectural Strengths: ${summary.project_alignment.architectural_strengths}`, 8.5, 'normal', [5, 150, 105], 12.5);
      cursorY += 3;
    }
    if (summary.project_alignment.project_limitations_or_cautions) {
      addWrappedText(`Implementation Caveats: ${summary.project_alignment.project_limitations_or_cautions}`, 8.5, 'normal', [180, 83, 9], 12.5);
      cursorY += 4;
    }
  }

  // ==========================================
  // 2. RESEARCH OBJECTIVES
  // ==========================================
  if (Array.isArray(summary.objectives) && summary.objectives.length > 0) {
    addSectionHeader('Research Objectives', [109, 40, 217]); // violet
    for (const obj of summary.objectives) {
      addBulletItem('•', obj, [109, 40, 217]);
    }
  }

  // ==========================================
  // 3. METHODOLOGY & APPROACH
  // ==========================================
  if (summary.methodology) {
    addSectionHeader('Methodology & Approach', [29, 78, 216]); // blue
    addWrappedText(summary.methodology, 9.5, 'normal', [30, 41, 59], 13.5);
  }

  // ==========================================
  // 4. DATASETS & BENCHMARKS
  // ==========================================
  if (Array.isArray(summary.datasets) && summary.datasets.length > 0) {
    addSectionHeader('Datasets & Benchmarks', [3, 105, 161]); // sky
    const datasetStr = summary.datasets.join(', ');
    addWrappedText(datasetStr, 9, 'normal', [14, 116, 144], 13);
  }

  // ==========================================
  // 5. KEY EMPIRICAL RESULTS
  // ==========================================
  if (Array.isArray(summary.results) && summary.results.length > 0) {
    addSectionHeader('Key Empirical Results', [5, 150, 105]); // emerald
    for (const res of summary.results) {
      addBulletItem('•', res, [5, 150, 105]);
    }
  }

  // ==========================================
  // 6. IDENTIFIED LIMITATIONS
  // ==========================================
  if (Array.isArray(summary.limitations) && summary.limitations.length > 0) {
    addSectionHeader('Identified Limitations & Caveats', [217, 119, 6]); // amber
    for (const lim of summary.limitations) {
      addBulletItem('•', lim, [217, 119, 6]);
    }
  }

  // ==========================================
  // 7. MENTIONED FUTURE SCOPE
  // ==========================================
  if (Array.isArray(summary.future_work_mentioned) && summary.future_work_mentioned.length > 0) {
    addSectionHeader('Future Research Scope', [126, 34, 206]); // purple
    for (const fw of summary.future_work_mentioned) {
      addBulletItem('•', fw, [126, 34, 206]);
    }
  }

  // ==========================================
  // RUNNING FOOTERS ON ALL PAGES
  // ==========================================
  const totalPages = doc.internal.getNumberOfPages();
  for (let i = 1; i <= totalPages; i++) {
    doc.setPage(i);

    // Footer dividing line
    doc.setDrawColor(226, 232, 240);
    doc.setLineWidth(0.5);
    doc.line(marginLeft, pageHeight - 26, pageWidth - marginRight, pageHeight - 26);

    // Footer text
    doc.setFontSize(8);
    doc.setFont('helvetica', 'normal');
    doc.setTextColor(148, 163, 184); // slate-400
    doc.text('ResearchMate AI  •  Automated Academic Intelligence', marginLeft, pageHeight - 14);

    doc.text(`Page ${i} of ${totalPages}`, pageWidth - marginRight, pageHeight - 14, { align: 'right' });
  }

  // ==========================================
  // CLEAN FILENAME & SAVE
  // ==========================================
  const sanitizedTitle = (paper.title || 'Paper_Insights')
    .replace(/[^a-zA-Z0-9_\-]/g, '_')
    .replace(/_+/g, '_')
    .substring(0, 45);

  const fileName = `ResearchMate_Insights_${sanitizedTitle}.pdf`;
  doc.save(fileName);
  return fileName;
}

/**
 * Generates and downloads a clean, comprehensive PDF report
 * containing the synthesized Research Gaps and Future Scope Blueprints.
 *
 * @param {Object} gapData - The gap analysis result payload.
 * @param {Object} contextMeta - Additional context metadata (workspaceName, etc.)
 */
export function exportResearchGapsToPdf(gapData, contextMeta = {}) {
  if (!gapData) {
    throw new Error('Gap analysis data is required for PDF export.');
  }

  const doc = new jsPDF({
    orientation: 'portrait',
    unit: 'pt',
    format: 'a4',
  });

  const pageWidth = doc.internal.pageSize.getWidth();
  const pageHeight = doc.internal.pageSize.getHeight();
  const marginLeft = 40;
  const marginRight = 40;
  const marginTop = 45;
  const marginBottom = 45;
  const contentWidth = pageWidth - marginLeft - marginRight;
  const maxY = pageHeight - marginBottom;

  let cursorY = marginTop;

  // Helper to append wrapped text, handling automatic page breaks
  function addWrappedText(text, fontSize = 9.5, fontStyle = 'normal', color = [30, 41, 59], lineHeight = 13.5, indent = 0) {
    if (!text) return;
    doc.setFontSize(fontSize);
    doc.setFont('helvetica', fontStyle);
    doc.setTextColor(...color);

    const lines = doc.splitTextToSize(String(text), contentWidth - indent);
    for (const line of lines) {
      if (cursorY + lineHeight > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }
      doc.text(line, marginLeft + indent, cursorY);
      cursorY += lineHeight;
    }
  }

  // Helper for section headings with accent indicator
  function addSectionHeader(title, accentColor = [109, 40, 217]) {
    if (cursorY + 45 > maxY) {
      doc.addPage();
      cursorY = marginTop;
    } else {
      cursorY += 12;
    }

    doc.setFillColor(...accentColor);
    doc.rect(marginLeft, cursorY - 10, 3.5, 13, 'F');

    doc.setFontSize(10.5);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(...accentColor);
    doc.text(title.toUpperCase(), marginLeft + 9, cursorY);
    cursorY += 5;

    doc.setDrawColor(226, 232, 240);
    doc.setLineWidth(0.5);
    doc.line(marginLeft, cursorY, marginLeft + contentWidth, cursorY);
    cursorY += 11;
  }

  // ==========================================
  // TOP BRANDING BANNER
  // ==========================================
  doc.setFillColor(15, 23, 42); // slate-900
  doc.rect(0, 0, pageWidth, 42, 'F');

  doc.setFillColor(139, 92, 246); // violet-500
  doc.rect(0, 42, pageWidth, 2.5, 'F');

  doc.setFontSize(11);
  doc.setFont('helvetica', 'bold');
  doc.setTextColor(255, 255, 255);
  doc.text('RESEARCHMATE AI', marginLeft, 26);

  doc.setFontSize(8.5);
  doc.setFont('helvetica', 'normal');
  doc.setTextColor(221, 214, 254); // violet-200
  doc.text('Research Gap & Future Scope Blueprint', marginLeft + 122, 26);

  const exportDate = new Date().toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
  doc.setTextColor(148, 163, 184); // slate-400
  doc.text(`Generated: ${exportDate}`, pageWidth - marginRight, 26, { align: 'right' });

  cursorY = 64;

  // ==========================================
  // REPORT TITLE & METADATA CARD
  // ==========================================
  doc.setFontSize(14);
  doc.setFont('helvetica', 'bold');
  doc.setTextColor(15, 23, 42); // slate-900
  doc.text('Research Gap & Future Opportunity Synthesis', marginLeft, cursorY);
  cursorY += 18;

  const analyzedCount = gapData.analyzed_papers?.length || gapData.metrics?.paper_count || 0;
  const filterLabel = contextMeta.filterLabel || (analyzedCount > 0 ? `${analyzedCount} Papers Analyzed` : 'Entire Collection');
  const synthesisMode = gapData.metrics?.fallback_mode ? 'Corpus Synthesis (Local Fallback)' : 'AI Model Synthesis';
  const cacheStatus = gapData.metrics?.cached ? 'Cached Result' : 'Live Synthesis';

  const metaItems = [
    `Scope: ${filterLabel}`,
    `Synthesis Engine: ${synthesisMode}`,
    `State: ${cacheStatus}`,
  ];
  if (contextMeta.workspaceName) {
    metaItems.unshift(`Workspace: ${contextMeta.workspaceName}`);
  }

  const metaText = metaItems.join('   •   ');
  const metaLines = doc.splitTextToSize(metaText, contentWidth - 16);
  const metaBoxHeight = metaLines.length * 12 + 12;

  if (cursorY + metaBoxHeight > maxY) {
    doc.addPage();
    cursorY = marginTop;
  }

  doc.setFillColor(248, 250, 252); // slate-50
  doc.setDrawColor(226, 232, 240); // slate-200
  doc.roundedRect(marginLeft, cursorY, contentWidth, metaBoxHeight, 4, 4, 'FD');

  doc.setFontSize(8.5);
  doc.setFont('helvetica', 'normal');
  doc.setTextColor(71, 85, 105); // slate-600

  let metaCursorY = cursorY + 11;
  for (const line of metaLines) {
    doc.text(line, marginLeft + 8, metaCursorY);
    metaCursorY += 12;
  }
  cursorY += metaBoxHeight + 8;

  // ==========================================
  // VALIDATION DISCLAIMER
  // ==========================================
  if (gapData.validation_disclaimer) {
    const discLines = doc.splitTextToSize(gapData.validation_disclaimer, contentWidth - 18);
    const discBoxHeight = discLines.length * 12 + 20;

    if (cursorY + discBoxHeight > maxY) {
      doc.addPage();
      cursorY = marginTop;
    }

    doc.setFillColor(254, 243, 199); // amber-100
    doc.setDrawColor(251, 191, 36); // amber-400
    doc.roundedRect(marginLeft, cursorY, contentWidth, discBoxHeight, 4, 4, 'FD');

    doc.setFontSize(8);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(180, 83, 9); // amber-700
    doc.text('ACADEMIC VALIDATION NOTICE', marginLeft + 9, cursorY + 12);

    doc.setFontSize(8);
    doc.setFont('helvetica', 'normal');
    doc.setTextColor(120, 53, 15); // amber-900

    let discY = cursorY + 23;
    for (const dLine of discLines) {
      doc.text(dLine, marginLeft + 9, discY);
      discY += 12;
    }
    cursorY += discBoxHeight + 10;
  }

  // ==========================================
  // 1. FUTURE SCOPE & OPPORTUNITY BLUEPRINTS
  // ==========================================
  const blueprints = gapData.future_scope_recommendations || [];
  if (Array.isArray(blueprints) && blueprints.length > 0) {
    addSectionHeader(`Future Research Opportunity Blueprints (${blueprints.length})`, [217, 119, 6]); // amber

    blueprints.forEach((rec, idx) => {
      if (cursorY + 55 > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }

      // Blueprint Header
      doc.setFontSize(9.5);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(180, 83, 9); // amber-700
      doc.text(`Blueprint #${idx + 1}: ${rec.research_direction || 'Research Direction'}`, marginLeft + 4, cursorY);
      cursorY += 14;

      // Research Question
      if (rec.research_question) {
        doc.setFontSize(9);
        doc.setFont('helvetica', 'bold');
        doc.setTextColor(30, 41, 59);
        addWrappedText(`"${rec.research_question}"`, 9, 'bold', [30, 41, 59], 13, 6);
      }

      // Suggested Methodology
      if (rec.suggested_methodology) {
        doc.setFontSize(8.5);
        doc.setFont('helvetica', 'normal');
        addWrappedText(`Suggested Methodology: ${rec.suggested_methodology}`, 8.5, 'normal', [71, 85, 105], 12.5, 6);
      }

      // Evaluation Parameters
      if (Array.isArray(rec.evaluation_parameters) && rec.evaluation_parameters.length > 0) {
        addWrappedText(`Evaluation Parameters: ${rec.evaluation_parameters.join(', ')}`, 8, 'normal', [100, 116, 139], 12, 6);
      }

      // Evidence Basis / Supporting Papers
      if (Array.isArray(rec.supporting_papers) && rec.supporting_papers.length > 0) {
        addWrappedText(`Evidence Basis: ${rec.supporting_papers.join('; ')}`, 8, 'italic', [148, 163, 184], 12, 6);
      }

      cursorY += 8;
    });
  }

  // ==========================================
  // 2. IDENTIFIED RESEARCH GAPS
  // ==========================================
  const gaps = gapData.research_gaps || [];
  if (Array.isArray(gaps) && gaps.length > 0) {
    addSectionHeader(`Identified Research Gaps (${gaps.length})`, [67, 56, 202]); // indigo

    gaps.forEach((gap, idx) => {
      if (cursorY + 50 > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }

      doc.setFontSize(9.5);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(67, 56, 202);
      doc.text(`${gap.gap_id || `GAP-${idx + 1}`}: ${gap.title || 'Untitled Gap'}`, marginLeft + 4, cursorY);
      cursorY += 13;

      if (gap.description) {
        addWrappedText(gap.description, 9, 'normal', [51, 65, 85], 13, 6);
      }

      if (gap.evidence_basis) {
        addWrappedText(`Evidence: ${gap.evidence_basis}`, 8.5, 'normal', [79, 70, 229], 12, 6);
      }

      if (Array.isArray(gap.supporting_papers) && gap.supporting_papers.length > 0) {
        addWrappedText(`Supporting Papers: ${gap.supporting_papers.join(', ')}`, 8, 'italic', [148, 163, 184], 12, 6);
      }

      cursorY += 8;
    });
  }

  // ==========================================
  // 3. DESIGN TRADE-OFFS & ARCHITECTURAL DILEMMAS
  // ==========================================
  const tradeoffs = gapData.design_tradeoffs || [];
  if (Array.isArray(tradeoffs) && tradeoffs.length > 0) {
    addSectionHeader(`Design Trade-Offs & Architectural Dilemmas (${tradeoffs.length})`, [2, 132, 199]); // sky/blue

    tradeoffs.forEach((td) => {
      if (cursorY + 45 > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }

      doc.setFontSize(9.5);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(2, 132, 199);
      doc.text(`•  ${td.dimension || 'Trade-off Dimension'}`, marginLeft + 4, cursorY);
      cursorY += 13;

      if (td.tradeoff_analysis) {
        addWrappedText(td.tradeoff_analysis, 9, 'normal', [51, 65, 85], 13, 12);
      }

      if (td.practical_implications) {
        addWrappedText(`Practical Implication: ${td.practical_implications}`, 8.5, 'normal', [71, 85, 105], 12, 12);
      }

      if (Array.isArray(td.supporting_papers) && td.supporting_papers.length > 0) {
        addWrappedText(`Evidence Basis: ${td.supporting_papers.join('; ')}`, 8, 'italic', [148, 163, 184], 11.5, 12);
      }

      cursorY += 6;
    });
  }

  // ==========================================
  // 4. RECURRING LIMITATIONS
  // ==========================================
  const limitations = gapData.recurring_limitations || [];
  if (Array.isArray(limitations) && limitations.length > 0) {
    addSectionHeader(`Recurring Empirical Limitations (${limitations.length})`, [217, 119, 6]); // amber

    limitations.forEach((lim) => {
      if (cursorY + 35 > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }

      doc.setFontSize(9);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(180, 83, 9);
      doc.text(`•  ${lim.theme || 'Limitation Theme'}`, marginLeft + 4, cursorY);
      cursorY += 12;

      if (lim.description) {
        addWrappedText(lim.description, 8.5, 'normal', [51, 65, 85], 12.5, 12);
      }

      if (Array.isArray(lim.supporting_papers) && lim.supporting_papers.length > 0) {
        addWrappedText(`Reported in: ${lim.supporting_papers.join(', ')}`, 8, 'italic', [148, 163, 184], 11.5, 12);
      }

      cursorY += 6;
    });
  }

  // ==========================================
  // 5. CONFLICTING FINDINGS
  // ==========================================
  const conflicts = gapData.conflicting_findings || [];
  if (Array.isArray(conflicts) && conflicts.length > 0) {
    addSectionHeader(`Conflicting Findings & Divergent Results (${conflicts.length})`, [225, 29, 72]); // rose

    conflicts.forEach((cf) => {
      if (cursorY + 35 > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }

      doc.setFontSize(9);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(225, 29, 72);
      doc.text(`•  ${cf.topic || 'Conflict Topic'}`, marginLeft + 4, cursorY);
      cursorY += 12;

      if (cf.conflict_description) {
        addWrappedText(cf.conflict_description, 8.5, 'normal', [51, 65, 85], 12.5, 12);
      }

      if (Array.isArray(cf.supporting_papers) && cf.supporting_papers.length > 0) {
        addWrappedText(`Divergence in: ${cf.supporting_papers.join(', ')}`, 8, 'italic', [148, 163, 184], 11.5, 12);
      }

      cursorY += 6;
    });
  }

  // ==========================================
  // 6. UNDEREXPLORED AREAS
  // ==========================================
  const underexplored = gapData.underexplored_areas || [];
  if (Array.isArray(underexplored) && underexplored.length > 0) {
    addSectionHeader(`Underexplored Research Areas (${underexplored.length})`, [5, 150, 105]); // emerald

    underexplored.forEach((ua) => {
      if (cursorY + 35 > maxY) {
        doc.addPage();
        cursorY = marginTop;
      }

      doc.setFontSize(9);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(5, 150, 105);
      doc.text(`•  ${ua.area || 'Research Area'}`, marginLeft + 4, cursorY);
      cursorY += 12;

      if (ua.rationale) {
        addWrappedText(ua.rationale, 8.5, 'normal', [51, 65, 85], 12.5, 12);
      }

      if (Array.isArray(ua.supporting_papers) && ua.supporting_papers.length > 0) {
        addWrappedText(`Supporting Papers: ${ua.supporting_papers.join(', ')}`, 8, 'italic', [148, 163, 184], 11.5, 12);
      }

      cursorY += 6;
    });
  }

  // ==========================================
  // RUNNING FOOTERS ON ALL PAGES
  // ==========================================
  const totalPages = doc.internal.getNumberOfPages();
  for (let i = 1; i <= totalPages; i++) {
    doc.setPage(i);

    doc.setDrawColor(226, 232, 240);
    doc.setLineWidth(0.5);
    doc.line(marginLeft, pageHeight - 26, pageWidth - marginRight, pageHeight - 26);

    doc.setFontSize(8);
    doc.setFont('helvetica', 'normal');
    doc.setTextColor(148, 163, 184); // slate-400
    doc.text('ResearchMate AI  •  Research Gap & Future Scope Blueprint', marginLeft, pageHeight - 14);

    doc.text(`Page ${i} of ${totalPages}`, pageWidth - marginRight, pageHeight - 14, { align: 'right' });
  }

  // ==========================================
  // CLEAN FILENAME & SAVE
  // ==========================================
  const dateStr = new Date().toISOString().slice(0, 10);
  const contextSlug = (contextMeta.workspaceName || contextMeta.workspaceId || 'Report')
    .substring(0, 25)
    .replace(/[^a-zA-Z0-9_\-]/g, '_')
    .replace(/_+/g, '_');

  const fileName = `ResearchMate_Research_Gaps_${contextSlug}_${dateStr}.pdf`;
  doc.save(fileName);
  return fileName;
}
