import { z } from 'zod';
import { validateIntake, type IntakePackage } from './intake-contract';

const editions = {
  'vikarabad-kp-laxmidevipalli-reservoir-gazette-2026': {
    hash: 'e75cd25f851775290b0ce63b9eb0a20979a3209712bfce2d30292cd46091cf8c',
    url: 'https://cdn.s3waas.gov.in/s3d3d9446802a44259755d38e6d163e820/uploads/2026/11/17954158642772.pdf',
    name: 'Vikarabad Gazette VKB-291/2026: K.P. Laxmidevipalli Balancing Reservoir',
    projectId: 'PRLIS K.P. Laxmidevipalli Balancing Reservoir',
  },
  'vikarabad-additional-rob-section-21-notice-2026': {
    hash: 'c9f5e1b11cfc97c4a277f96f475fbe504575f90b027e081415e51d661c371f23',
    url: 'https://cdn.s3waas.gov.in/s3d3d9446802a44259755d38e6d163e820/uploads/2026/11/17949868083829.pdf',
    name: 'Vikarabad Section 21 notice: additional railway overbridge and existing ROB improvements',
    projectId: 'Vikarabad additional ROB and existing ROB improvements',
  },
  'vikarabad-eerlapally-right-main-canal-form-vi-2026': {
    hash: 'aa87ee7543ab081ec5544a6602506de4745a139c5085eb2b2d162d9ec431e5a8',
    url: 'https://cdn.s3waas.gov.in/s3d3d9446802a44259755d38e6d163e820/uploads/2026/08/17870500294460.pdf',
    name: 'Vikarabad Gazette VKB-118/2026: Eerlapally Right Main Canal',
    projectId: 'MNK Lift Irrigation Scheme Eerlapally Right Main Canal',
  },
} as const;

type SourceId = keyof typeof editions;

const candidateSchema = z
  .object({
    id: z.string().min(1).max(240),
    stateCode: z.literal('36'),
    financialYear: z.literal('2026-2027'),
    district: z.literal('Vikarabad'),
    districtAreaId: z.literal('vikarabad-district'),
    title: z.string().min(1).max(1000),
    sourceProjectId: z.enum([
      'PRLIS K.P. Laxmidevipalli Balancing Reservoir',
      'Vikarabad additional ROB and existing ROB improvements',
      'MNK Lift Irrigation Scheme Eerlapally Right Main Canal',
    ]),
    officialIds: z.array(z.string().min(1)).min(2).max(3),
    projectIdBasis: z.literal('official_gazette_or_notice_identifiers'),
    purpose: z.enum(['irrigation', 'transport']),
    stage: z.enum([
      'land_acquisition_project_notice',
      'land_acquisition_section_21_claims_notice',
      'preliminary_land_acquisition_notification',
    ]),
    stageDate: z.iso.date(),
    stageDateBasis: z.enum([
      'district_notice_start_date',
      'printed_notice_date',
      'district_form_register_date',
    ]),
    publishingAuthority: z.enum([
      'District Collector, Vikarabad',
      'Land Acquisition Officer and Revenue Divisional Officer, Vikarabad',
    ]),
    mandals: z.array(z.string().min(1)).min(1).max(5),
    villages: z.array(z.string().min(1)).min(1).max(10),
    sourceExtent: z.string().min(1).max(300),
    location: z.null(),
    locationPrecision: z.literal('district'),
    projectCostRupees: z.null(),
    contractAmountRupees: z.null(),
    paymentAmountRupees: z.null(),
    completionDate: z.null(),
    sourceDocumentContainsAffectedPartyRecords: z.literal(true),
    reviewStatus: z.literal('awaiting_review'),
    publicationApproved: z.literal(false),
    source: z
      .object({
        url: z.url(),
        sha256: z.string().regex(/^[a-f0-9]{64}$/),
        retrievedAt: z.iso.datetime({ offset: true }),
        locator: z.string().min(1).max(1200),
        publicationDate: z.iso.date(),
      })
      .passthrough(),
    notes: z.string().min(1).max(3000),
  })
  .passthrough();

const candidatesSchema = z
  .object({
    version: z.literal('state-development-candidates/1'),
    stateCode: z.literal('36'),
    projectCandidates: z.array(z.unknown()),
  })
  .passthrough();

const documentSchema = z
  .object({
    sourceId: z.enum(Object.keys(editions) as [SourceId, ...SourceId[]]),
    url: z.url(),
    sha256: z.string().regex(/^[a-f0-9]{64}$/),
    retrievedAt: z.iso.datetime({ offset: true }),
    contentType: z.literal('application/pdf'),
    permissionStatus: z.literal('review_pending'),
    publication: z.literal('private_only'),
    publicationDate: z.iso.date(),
    bytes: z
      .number()
      .int()
      .positive()
      .max(10 * 1024 * 1024),
  })
  .passthrough();

const checkpointSchema = z
  .object({
    code: z.literal('36'),
    documents: z.array(z.record(z.string(), z.unknown())),
  })
  .passthrough();

export function prepareVikarabadDistrictProjectIntake(
  candidatesInput: unknown,
  checkpointInput: unknown,
): IntakePackage {
  const candidates = candidatesSchema.parse(candidatesInput);
  const checkpoint = checkpointSchema.parse(checkpointInput);
  const documents = checkpoint.documents
    .filter((document) => typeof document.sourceId === 'string' && document.sourceId in editions)
    .map((document) => documentSchema.parse(document));
  if (documents.length !== 3 || new Set(documents.map((document) => document.sourceId)).size !== 3)
    throw new Error('Expected three distinct Vikarabad project-notice documents');

  const documentByHash = new Map(documents.map((document) => [document.sha256, document]));
  for (const document of documents) {
    const edition = editions[document.sourceId];
    if (document.sha256 !== edition.hash || document.url !== edition.url)
      throw new Error('Vikarabad project-notice source identity changed');
  }

  const rows = z
    .array(candidateSchema)
    .parse(
      candidates.projectCandidates.filter(
        (row) =>
          typeof row === 'object' &&
          row !== null &&
          'source' in row &&
          typeof row.source === 'object' &&
          row.source !== null &&
          'sha256' in row.source &&
          typeof row.source.sha256 === 'string' &&
          documentByHash.has(row.source.sha256),
      ),
    );
  const expectedProjects = new Set(
    Object.values(editions).map((edition) => `${edition.hash}:${edition.projectId}`),
  );
  const actualProjects = new Set(rows.map((row) => `${row.source.sha256}:${row.sourceProjectId}`));
  if (
    rows.length !== 3 ||
    actualProjects.size !== expectedProjects.size ||
    [...actualProjects].some((identity) => !expectedProjects.has(identity))
  )
    throw new Error('Expected one bounded project from each Vikarabad notice');

  const projects = rows.map((row) => {
    const document = documentByHash.get(row.source.sha256)!;
    const edition = editions[document.sourceId];
    if (
      row.source.url !== document.url ||
      row.source.retrievedAt !== document.retrievedAt ||
      row.source.publicationDate !== document.publicationDate ||
      row.stageDate !== document.publicationDate ||
      row.sourceProjectId !== edition.projectId
    )
      throw new Error('Vikarabad project source identity or date changed');
    const receipt = {
      id: `${row.id}:project-header`,
      title: edition.name,
      url: row.source.url,
      documentHash: row.source.sha256,
      locator: row.source.locator,
      retrievedAt: row.source.retrievedAt,
      rawText: `${row.stage} dated ${row.stageDate}; ${row.sourceExtent}; ${row.mandals.join(', ')} mandal(s); ${row.villages.join(', ')} village(s).`,
      permission:
        'Official public district record; affected-party, parcel and compensation schedules remain private and reuse requires owner review.',
    };
    const missingStage = (
      id: 'sanction' | 'award' | 'payment' | 'completion',
      label: string,
      description: string,
    ) => ({
      id,
      label,
      state: 'missing' as const,
      date: null,
      amount: null,
      description,
      reviewStatus: 'pending' as const,
      receipts: [],
    });
    return {
      id: row.id,
      title: row.title,
      purpose: row.purpose,
      state: 'Telangana',
      district: row.district,
      areaId: row.districtAreaId,
      financialYear: row.financialYear,
      officialIds: row.officialIds,
      location: null,
      locationPrecision: 'district' as const,
      authority: null,
      authorityReceipt: null,
      physicalVerification:
        'Not performed; project-header evidence from an official district record only.',
      summary: `${row.stage.replaceAll('_', ' ')} dated ${row.stageDate}. Source extent: ${row.sourceExtent}. Named geography: ${row.mandals.join(', ')} mandal(s); ${row.villages.join(', ')} village(s). Affected-party, parcel and compensation schedules are excluded.`,
      roles: [
        {
          id: `${row.id}:district-record-publisher-role`,
          name: row.publishingAuthority,
          role: 'land-acquisition record publisher',
          organisation: 'Vikarabad District Administration',
          receipt,
          photoUrl: null,
          photoSource: null,
          identityBasis: 'official_id' as const,
        },
      ],
      stages: [
        missingStage(
          'sanction',
          'Administrative or financial sanction',
          'Not established by the normalized project header.',
        ),
        missingStage('award', 'Contract award', 'No tender or contract award is normalized.'),
        missingStage('payment', 'Payment', 'No bill, payee or payment is normalized.'),
        missingStage(
          'completion',
          'Completion',
          'No physical progress or completion evidence is normalized.',
        ),
      ],
      money: [],
    };
  });

  const cutoff = documents
    .map((document) => document.retrievedAt.slice(0, 10))
    .sort()
    .at(-1)!;
  return validateIntake({
    version: 'hisaab-intake/1',
    batchId: `telangana-vikarabad-district-projects-${cutoff}`,
    jurisdiction: '36',
    cutoff,
    sources: documents.map((document) => {
      const edition = editions[document.sourceId];
      return {
        id: document.sourceId,
        name: edition.name,
        family: 'district_land_acquisition_gazette',
        hash: document.sha256,
        url: document.url,
        storagePath: `${document.sourceId}/${document.sha256}`,
        contentType: document.contentType,
        retrievedAt: document.retrievedAt,
        reuseBasis:
          'Official public Vikarabad record; affected-party, parcel and compensation schedules remain private and reuse rights require owner review.',
      };
    }),
    projects,
    funding: [],
    assets: [],
    contracts: [],
    payments: [],
    allocations: [],
    parties: [],
    completion: [],
    coverage: {
      denominator: null,
      denominatorSource: null,
      years: ['2026-2027'],
      missing: [
        'These three project headers are not a denominator for Vikarabad District projects.',
        'Administrative and financial sanction, total cost, contract, payment, progress and completion remain missing.',
        'Village and mandal names do not establish a precise project geometry or map point.',
        'Affected-party names, parcel schedules, compensation claims and payees are deliberately excluded and remain private.',
      ],
      nextAction:
        'Obtain non-personal sanction orders, implementing-agency records, project geometry, contracts, bills, payments and completion evidence.',
      checkpoint:
        'Three official source hashes and project headers were validated locally; originals, linked gazettes, affected-party schedules and generated candidates remain private and unapproved.',
    },
  }).package;
}
