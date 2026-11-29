import { describe, expect, it } from 'vitest';
import { prepareVikarabadDistrictProjectIntake } from '../src/lib/vikarabad-district-project-intake';

const sources = [
  {
    sourceId: 'vikarabad-kp-laxmidevipalli-reservoir-gazette-2026',
    url: 'https://cdn.s3waas.gov.in/s3d3d9446802a44259755d38e6d163e820/uploads/2026/11/17954158642772.pdf',
    sha256: 'e75cd25f851775290b0ce63b9eb0a20979a3209712bfce2d30292cd46091cf8c',
    projectId: 'PRLIS K.P. Laxmidevipalli Balancing Reservoir',
    title: 'K.P. Laxmidevipalli Balancing Reservoir',
    purpose: 'irrigation',
    stage: 'land_acquisition_project_notice',
    stageDateBasis: 'district_notice_start_date',
    authority: 'District Collector, Vikarabad',
    date: '2026-11-23',
    ids: ['Gazette VKB-291/2026', 'PRLIS'],
  },
  {
    sourceId: 'vikarabad-additional-rob-section-21-notice-2026',
    url: 'https://cdn.s3waas.gov.in/s3d3d9446802a44259755d38e6d163e820/uploads/2026/11/17949868083829.pdf',
    sha256: 'c9f5e1b11cfc97c4a277f96f475fbe504575f90b027e081415e51d661c371f23',
    projectId: 'Vikarabad additional ROB and existing ROB improvements',
    title: 'Vikarabad additional railway overbridge',
    purpose: 'transport',
    stage: 'land_acquisition_section_21_claims_notice',
    stageDateBasis: 'printed_notice_date',
    authority: 'Land Acquisition Officer and Revenue Divisional Officer, Vikarabad',
    date: '2026-10-30',
    ids: ['B/1557/2024', 'Gazette VKB-04/2025', 'Gazette VKB-44/2026'],
  },
  {
    sourceId: 'vikarabad-eerlapally-right-main-canal-form-vi-2026',
    url: 'https://cdn.s3waas.gov.in/s3d3d9446802a44259755d38e6d163e820/uploads/2026/08/17870500294460.pdf',
    sha256: 'aa87ee7543ab081ec5544a6602506de4745a139c5085eb2b2d162d9ec431e5a8',
    projectId: 'MNK Lift Irrigation Scheme Eerlapally Right Main Canal',
    title: 'Eerlapally Right Main Canal',
    purpose: 'irrigation',
    stage: 'preliminary_land_acquisition_notification',
    stageDateBasis: 'district_form_register_date',
    authority: 'District Collector, Vikarabad',
    date: '2026-08-17',
    ids: ['Gazette VKB-118/2026', 'G/1478/2026'],
  },
];

function fixture() {
  const retrievedAt = '2026-11-29T20:12:22.959187+00:00';
  return {
    candidates: {
      version: 'state-development-candidates/1',
      stateCode: '36',
      projectCandidates: sources.map((source) => ({
        id: `${source.sha256}:p1:project-header`,
        stateCode: '36',
        financialYear: '2026-2027',
        district: 'Vikarabad',
        districtAreaId: 'vikarabad-district',
        title: source.title,
        sourceProjectId: source.projectId,
        officialIds: source.ids,
        projectIdBasis: 'official_gazette_or_notice_identifiers',
        purpose: source.purpose,
        stage: source.stage,
        stageDate: source.date,
        stageDateBasis: source.stageDateBasis,
        publishingAuthority: source.authority,
        mandals: ['Example Mandal'],
        villages: ['Example Village'],
        sourceExtent: 'Source-reported extent',
        location: null,
        locationPrecision: 'district',
        projectCostRupees: null,
        contractAmountRupees: null,
        paymentAmountRupees: null,
        completionDate: null,
        sourceDocumentContainsAffectedPartyRecords: true,
        reviewStatus: 'awaiting_review',
        publicationApproved: false,
        source: {
          url: source.url,
          sha256: source.sha256,
          retrievedAt,
          locator: 'Original PDF project header only',
          publicationDate: source.date,
        },
        notes: 'Synthetic project header; private schedules are excluded.',
      })),
    },
    checkpoint: {
      code: '36',
      documents: sources.map((source) => ({
        sourceId: source.sourceId,
        url: source.url,
        sha256: source.sha256,
        retrievedAt,
        contentType: 'application/pdf',
        permissionStatus: 'review_pending',
        publication: 'private_only',
        publicationDate: source.date,
        bytes: 1_000_000,
      })),
    },
  };
}

describe('Vikarabad District project intake preparation', () => {
  it('produces three project-header records without personal or financial data', () => {
    const input = fixture();
    const batch = prepareVikarabadDistrictProjectIntake(input.candidates, input.checkpoint);
    expect(batch.version).toBe('hisaab-intake/1');
    expect(batch.sources).toHaveLength(3);
    expect(batch.projects).toHaveLength(3);
    expect(batch.projects.every((project) => project.district === 'Vikarabad')).toBe(true);
    expect(batch.projects.every((project) => project.location === null)).toBe(true);
    expect(batch.projects.every((project) => project.money.length === 0)).toBe(true);
    expect(batch.projects.every((project) => project.stages.length === 4)).toBe(true);
    expect(batch.funding).toEqual([]);
    expect(batch.payments).toEqual([]);
    expect(batch.parties).toEqual([]);
    expect(JSON.stringify(batch)).not.toContain('affected person');
  });

  it('rejects changed source identity and incomplete project sets', () => {
    const changed = fixture();
    changed.checkpoint.documents[0].sha256 = 'a'.repeat(64);
    expect(() =>
      prepareVikarabadDistrictProjectIntake(changed.candidates, changed.checkpoint),
    ).toThrow();

    const incomplete = fixture();
    incomplete.candidates.projectCandidates.pop();
    expect(() =>
      prepareVikarabadDistrictProjectIntake(incomplete.candidates, incomplete.checkpoint),
    ).toThrow('Expected one bounded project from each Vikarabad notice');
  });
});
