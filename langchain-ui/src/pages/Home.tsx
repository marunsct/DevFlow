import { browserCanNotify, wantNotifications } from '../lib/notify';
import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { UploadCloud, FileText, PlayCircle, FolderOpen } from 'lucide-react';
import { api, createRun, deleteRun, startRun, getFrontierStatus, getOperatorHealth, getOutcomes, pullRequestDeliveryOn, uploadCodebase, type FrontierStatus, type RunForecast, type WaitingRun } from '../api';
import type { RunFit } from '../types';
import { Link } from 'react-router-dom';
import { typicalTime } from '../lib/runSummary';
import { describeServer, holdingTheModel, useServerHealth } from '../lib/serverHealth';
import { CriteriaPreview } from '../components/CriteriaPreview';
import { Button, Checkbox, Input, Textarea } from '../ui';

const DRAFT = 'devflow.briefDraft';
const readDraft = (): string => {
  try {
    return localStorage.getItem(DRAFT) ?? '';
  } catch {
    return '';
  }
};
const keepDraft = (text: string): void => {
  try {
    if (text) localStorage.setItem(DRAFT, text);
    else localStorage.removeItem(DRAFT);
  } catch {
    /* the draft lives in this page only */
  }
};
import { INTERNET_LOOKUPS, readRunDefaults, saveRunDefaults, type InternetLookups } from '../lib/runDefaults';

// How much the run stops for the person who started it: three answers to one
// question, each exactly the settings the form has always sent.
type Involvement = 'hands_off' | 'review_stages' | 'every_step';
const INVOLVEMENT: { id: Involvement; title: string; text: string }[] = [
  { id: 'hands_off', title: 'Hands-off', text: 'Nothing stops for you. The run comes back when the product is done or something fails.' },
  { id: 'review_stages', title: 'Review the key stages', text: 'Every file write and tool call goes ahead; the run stops at the reviews you keep below.' },
  { id: 'every_step', title: 'Approve every step', text: 'The reviews below, and each file write and tool call asked before it runs: hundreds of approvals on a long build.' },
];

const GATES = [
  ['reviewIntake', 'Product intake', 'What the brief asks for, read back before anything is designed.'],
  ['reviewTechSpec', 'Technical specification', 'The design the build follows.'],
  ['reviewAcceptance', 'Acceptance tests', 'The tests that decide when the product is done, before they are locked.'],
  ['reviewPlan', 'The sprint plan', 'How the work is split into sprints, before any is built. It waits for your go or your direction; with no answer it goes on by itself after 15 minutes.'],
  ['reviewSprint', 'End of each sprint', 'With the criteria that pass, screenshots and decisions. A requested change becomes a tracked change request.'],
  ['reviewRelease', 'Release', 'The finished product, once every acceptance criterion passes.'],
  ['reviewEscalation', 'When work is stuck', 'You decide to go on or try again with your guidance. Off, the run decides and records why.'],
] as const;

const Step: React.FC<{ n: number; title: string; aside?: React.ReactNode; children: React.ReactNode }> = ({ n, title, aside, children }) => (
  <section aria-labelledby={`step-${n}`} className="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-4">
    <span aria-hidden className="mt-0.5 flex h-7 w-7 items-center justify-center rounded-full bg-accent-soft text-sm font-semibold text-primary">{n}</span>
    <div className="space-y-3 min-w-0">
      <div className="flex items-baseline justify-between gap-3">
        <h2 id={`step-${n}`} className="text-base font-semibold text-text-primary">{title}</h2>
        {aside}
      </div>
      {children}
    </div>
  </section>
);

const Choice: React.FC<{ id: string; on: boolean; onPick: () => void; title: string; text: React.ReactNode; extra?: React.ReactNode }> = ({ id, on, onPick, title, text, extra }) => (
  <button
    id={id}
    type="button"
    role="radio"
    aria-checked={on}
    onClick={onPick}
    className={`flex-1 rounded-xl border px-4 py-3 text-left transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/50 ${
      on ? 'border-primary bg-accent-soft' : 'border-border bg-surface hover:border-text-muted'
    }`}
  >
    <span className={`block text-sm font-semibold ${on ? 'text-primary' : 'text-text-primary'}`}>{title}</span>
    <span className="mt-1 block text-xs text-text-secondary leading-relaxed">{text}</span>
    {extra && <span className="mt-1.5 block text-xs font-medium text-text-primary">{extra}</span>}
  </button>
);

/** The run's spending ceiling in words, for the paid-model confirmation. */
const ceilingWords = (ceiling: number | null | undefined) =>
  ceiling
    ? `The run is paused when its known spend reaches ${'$'}${ceiling.toFixed(2)} (MAX_RUN_COST_USD).`
    : 'No spending ceiling is set (MAX_RUN_COST_USD): the run spends until it ends.';

export const Home: React.FC = () => {
  const [files, setFiles] = useState<File[]>([]);
  const [workspaceLabel, setWorkspaceLabel] = useState<string>('');
  const [runName, setRunName] = useState<string>('');
  const [allowSubdirectories, setAllowSubdirectories] = useState<boolean>(true);
  // Unattended is the whole point of the choice: nothing pauses for a human,
  // so the run only comes back when it finishes or fails. Supervised keeps the
  // individual gates, which are then worth showing separately.
  const [unattended, setUnattended] = useState<boolean>(false);
  // Approval mode asks at decisions, not at every file: the review gates below
  // are where a person decides, so per-action prompts start switched off.
  const [autoApprove, setAutoApprove] = useState<boolean>(true);
  // How this run delivers. Chosen per run: it is not a setting of the models.
  const [deliveryMode, setDeliveryMode] = useState<'fast' | 'thorough'>('fast');
  // Whether the stages that need judgement use the frontier model. Off, every
  // stage runs on the local build model. Off by default and never ticked by a saved
  // default (combined plan item 11): a paid model is a choice made for each run.
  const [useFrontierModel, setUseFrontierModel] = useState<boolean>(false);
  // The person's yes to spending on a paid frontier model for this run, asked beside the box.
  const [paidConfirmed, setPaidConfirmed] = useState(false);
  // The server's refusal of a paid start the form did not know to ask about (its words name the model and ceiling).
  const [paidRefused, setPaidRefused] = useState<string | null>(null);
  // What the agents may look up on the internet in this run (plan WL.3); kept with the run.
  const [internetLookups, setInternetLookups] = useState<InternetLookups>('always');
  // Consent to product research (plan HK.10): asked afresh for every run, never kept with the form's defaults.
  const [productResearch, setProductResearch] = useState<boolean>(false);
  // Minutes a review gate waits for a person before approving itself; blank
  // waits however long it takes.
  const [approvalTimeout, setApprovalTimeout] = useState<string>('');
  // Whether this browser is told when a run that stops for a person needs them (LR.33): on unless refused before.
  const [notifyMe, setNotifyMe] = useState<boolean>(() => browserCanNotify() && Notification.permission !== 'denied');
  // What a run of each delivery mode has typically taken here.
  const [forecast, setForecast] = useState<Record<string, RunForecast | null>>({});
  useEffect(() => {
    getOutcomes().then((data) => setForecast(data.forecast)).catch(() => setForecast({}));
  }, []);
  const [reviewIntake, setReviewIntake] = useState<boolean>(true);
  const [reviewTechSpec, setReviewTechSpec] = useState<boolean>(true);
  const [reviewAcceptance, setReviewAcceptance] = useState<boolean>(true);
  // The plan gate (plan WS.3): off unless chosen, as it is a go asked for before the build.
  const [reviewPlan, setReviewPlan] = useState<boolean>(false);
  const [reviewSprint, setReviewSprint] = useState<boolean>(true);
  const [reviewRelease, setReviewRelease] = useState<boolean>(true);
  const [reviewEscalation, setReviewEscalation] = useState<boolean>(true);
  // The form opens as the owner last started a run (plan UI-S5): read once, and
  // only what was saved replaces the defaults above.
  useEffect(() => {
    let live = true;
    readRunDefaults().then((saved) => {
      if (!live || !saved) return;
      if (saved.delivery_mode) setDeliveryMode(saved.delivery_mode);
      if (saved.internet_lookups && INTERNET_LOOKUPS.some(([id]) => id === saved.internet_lookups)) setInternetLookups(saved.internet_lookups);
      if (saved.unattended !== undefined) setUnattended(saved.unattended);
      if (saved.auto_approve !== undefined) setAutoApprove(saved.auto_approve);
      if (saved.approval_timeout_minutes) setApprovalTimeout(String(saved.approval_timeout_minutes));
      if (saved.allow_subdirectories !== undefined) setAllowSubdirectories(saved.allow_subdirectories);
      const reviews = saved.reviews ?? {};
      const take = (key: string, set: (on: boolean) => void) => { if (key in reviews) set(reviews[key]); };
      take('product_intake', setReviewIntake);
      take('technical_specification', setReviewTechSpec);
      take('acceptance_tests', setReviewAcceptance);
      take('sprint_plan', setReviewPlan);
      take('sprint', setReviewSprint);
      take('release', setReviewRelease);
      take('escalation', setReviewEscalation);
    });
    return () => {
      live = false;
    };
  }, []);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const navigate = useNavigate();
  const health = useServerHealth();
  const holder = holdingTheModel(health);
  // F5: runs that wait for a worker, each with its place; a run started now joins the end.
  const [waiting, setWaiting] = useState<WaitingRun[]>([]);
  useEffect(() => {
    let live = true;
    getOperatorHealth().then((found) => live && setWaiting(found.runs?.waiting ?? [])).catch(() => undefined);
    return () => { live = false; };
  }, []);
  // The brief as text, beside or instead of its files (plan BG.10); kept as a
  // draft in this browser until a run starts from it.
  // A change request written beside a part of the preview's page (plan WS.5) arrives as the brief.
  const pointedBrief = (useLocation().state as { brief?: unknown } | null)?.brief;
  const [briefText, setBriefText] = useState<string>(() => (typeof pointedBrief === 'string' ? pointedBrief : readDraft()));
  // The text of the brief's text files, for the criteria preview.
  const [fileText, setFileText] = useState('');
  useEffect(() => {
    let live = true;
    const readable = files.filter((file) => /\.(md|txt)$/i.test(file.name));
    Promise.all(readable.map((file) => file.text()))
      .then((texts) => live && setFileText(texts.join('\n\n')))
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [files]);
  // Who reviews the run: the person starting it.
  const [reviewer, setReviewer] = useState('');
  useEffect(() => {
    let live = true;
    api.get('/auth/me').then((me) => live && setReviewer(String(me.data?.username ?? ''))).catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);
  // The brief's size, from its criteria preview: the estimates scale with it.
  const [criteriaCount, setCriteriaCount] = useState<number | null>(null);
  // A brief too large for what has been measured (red) starts only once the person confirms it (owner, 2026-12-04):
  // seen in the preview, or in the server's refusal for a brief the preview could not read (a PDF, say).
  const [fit, setFit] = useState<RunFit | null>(null);
  const [refusedForSize, setRefusedForSize] = useState<string | null>(null);
  const [largeConfirmed, setLargeConfirmed] = useState(false);
  // Whether the frontier model is configured and answering, asked when the box is ticked.
  const [frontier, setFrontier] = useState<FrontierStatus | null>(null);
  // Asked once on opening, so the box can say at once whether the model is paid and what bounds the spend.
  useEffect(() => {
    let live = true;
    getFrontierStatus()
      .then((found) => { if (live && found) setFrontier(found); })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);
  useEffect(() => {
    if (!useFrontierModel) return;
    let live = true;
    getFrontierStatus().then((found) => live && setFrontier(found)).catch(() => undefined);
    return () => {
      live = false;
    };
  }, [useFrontierModel]);
  // An existing codebase to start from, as an archive (a brownfield run).
  const [codebase, setCodebase] = useState<File | null>(null);
  // Or a Git repository to clone (F4a). The token is sent with the start only, never kept or shown again.
  const [gitUrl, setGitUrl] = useState('');
  const [gitRef, setGitRef] = useState('');
  const [gitToken, setGitToken] = useState('');
  // WS.7: a token that may open a pull request on that repository, offered only while PULL_REQUEST_DELIVERY is on.
  // Sent with the start only and cleared once sent; never kept in the browser or shown again.
  const [deliveryToken, setDeliveryToken] = useState('');
  const [pullRequestsOn, setPullRequestsOn] = useState(false);
  useEffect(() => {
    let live = true;
    void pullRequestDeliveryOn().then((on) => { if (live) setPullRequestsOn(on === true); }).catch(() => undefined);
    return () => {
      live = false;
    };
  }, []);
  // A change to a finished run's product (LR.35): the new run starts from that product, with this brief as the change.
  const [searchParams] = useSearchParams();
  const changeOf = searchParams.get('changeOf');
  const hasBrief = files.length > 0 || briefText.trim().length > 0;
  // A confirmation is for the brief it was given on: a changed brief asks again.
  const briefChanged = () => {
    setLargeConfirmed(false);
    setRefusedForSize(null);
  };
  const needsConfirmation = Boolean(fit?.needs_confirmation) || refusedForSize !== null;
  // A paid frontier model needs the person's yes; one whose status is not known yet is treated as paid.
  const paidModel = useFrontierModel && (paidRefused !== null || frontier?.paid !== false);
  const paidUnconfirmed = paidModel && !paidConfirmed;
  const chooseFrontier = (on: boolean) => {
    setUseFrontierModel(on);
    setPaidConfirmed(false);
    if (!on) setPaidRefused(null);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setFiles(Array.from(e.target.files));
      briefChanged();
      setError(null);
    }
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      setFiles(Array.from(e.dataTransfer.files));
      briefChanged();
      setError(null);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!hasBrief) {
      setError('Write the brief or add its documents.');
      return;
    }
    if (codebase && gitUrl.trim()) {
      setError('Start from an archive or from a Git repository, not both.');
      return;
    }
    if (useFrontierModel) {
      const status = frontier ?? (await getFrontierStatus().catch(() => null));
      if (status?.problem) {
        setError(status.problem);
        return;
      }
    }
    if (paidUnconfirmed) {
      setError('The frontier model is paid: confirm the spend beside it, or untick it to run on the local model.');
      return;
    }

    if (notifyMe && involvement !== 'hands_off') void wantNotifications(true);
    setIsUploading(true);
    setError(null);

    // A run that was created but could not start is deleted, not left behind
    // as an orphan in the list (plan BG.10, G9).
    let created: string | null = null;
    try {
      const written = briefText.trim() ? [new File([briefText], 'brief.md', { type: 'text/markdown' })] : [];
      const runData = await createRun([...files, ...written]);
      created = runData.run_id;
      // The upload is only stored: the run unpacks it at start when the start names it. Found in a review: the
      // id was dropped here, so a run "from existing code" was built from an empty workspace.
      const uploaded = codebase ? ((await uploadCodebase(runData.run_id, codebase)) as { upload_id?: string }) : null;

      const payload: any = {
        source: uploaded?.upload_id ? { type: 'archive', upload_id: uploaded.upload_id }
          : gitUrl.trim() ? {
              type: 'git', url: gitUrl.trim(), ref: gitRef.trim() || undefined, token: gitToken || undefined,
              delivery_token: (pullRequestsOn && deliveryToken.trim()) || undefined,
            }
          : changeOf ? { type: 'run', run_id: changeOf } : undefined,
        // The person starting the run reviews it.
        reviewer: reviewer || undefined,
        name: runName.trim() || undefined,
        workspace_label: workspaceLabel || undefined,
        allow_subdirectories: allowSubdirectories,
        auto_approve: unattended || autoApprove,
        delivery_mode: deliveryMode,
        use_frontier_model: useFrontierModel,
        internet_lookups: internetLookups,
        product_research: internetLookups !== 'off' && productResearch,
        approval_timeout_minutes:
          !unattended && parseInt(approvalTimeout, 10) > 0 ? parseInt(approvalTimeout, 10) : undefined,
        confirm_large_brief: needsConfirmation && largeConfirmed ? true : undefined,
        confirm_paid_model: useFrontierModel && paidConfirmed ? true : undefined,
        review_policy: unattended
          ? { product_intake: false, technical_specification: false, acceptance_tests: false, sprint_plan: false, sprint: false, release: false, escalation: false }
          : {
              product_intake: reviewIntake,
              technical_specification: reviewTechSpec,
              acceptance_tests: reviewAcceptance,
              sprint_plan: reviewPlan,
              sprint: reviewSprint,
              release: reviewRelease,
              escalation: reviewEscalation
            }
      };
      
      // Provider, model and base URL are deliberately NOT sent.
      //
      // They used to be copied here from the settings endpoint and posted as
      // per-run "overrides". They were never a choice - this page has no
      // control for picking a different model - so each run silently snapshotted
      // whatever global config happened to say at the moment it started, and
      // that snapshot then outranked the Settings page forever. Changing the
      // model or the endpoint afterwards could not reach a run that already
      // existed. A run now inherits current settings on every attempt.
      //
      // Per-run overrides still exist for API callers who genuinely want one;
      // this form just isn't one of them.

      setDeliveryToken('');
      await startRun(runData.run_id, payload);
      await saveRunDefaults({
        delivery_mode: deliveryMode,
        use_frontier_model: useFrontierModel,
        internet_lookups: internetLookups,
        unattended,
        auto_approve: autoApprove,
        approval_timeout_minutes: parseInt(approvalTimeout, 10) > 0 ? parseInt(approvalTimeout, 10) : null,
        allow_subdirectories: allowSubdirectories,
        reviews: {
          product_intake: reviewIntake,
          technical_specification: reviewTechSpec,
          acceptance_tests: reviewAcceptance,
          sprint_plan: reviewPlan,
          sprint: reviewSprint,
          release: reviewRelease,
          escalation: reviewEscalation,
        },
      });
      keepDraft('');
      navigate(`/runs/${runData.run_id}`);
    } catch (err: any) {
      // The message only: a request error carries the request it failed on, tokens included.
      console.error(err?.message ?? 'The run could not start.');
      if (created) await deleteRun(created).catch(() => undefined);
      if (err.response?.status === 428 && String(err.response?.data?.detail ?? '').includes('confirm_paid_model')) {
        // A paid model the form did not know to ask about: the server's words name it and the ceiling; asked beside the box.
        setPaidRefused(String(err.response?.data?.detail ?? '').split(' To start it anyway')[0]);
        setPaidConfirmed(false);
        setError(null);
      } else if (err.response?.status === 428) {
        // Too large to start unconfirmed: the confirm step below the preview says why and asks.
        setRefusedForSize(String(err.response?.data?.detail ?? '').split(' To start it anyway')[0]);
        setLargeConfirmed(false);
        setError(null);
      } else {
        setError(err.response?.data?.detail || err.message || "An error occurred during upload.");
      }
      setIsUploading(false);
    }
  };

  const involvement: Involvement = unattended ? 'hands_off' : autoApprove ? 'review_stages' : 'every_step';
  const chooseInvolvement = (next: Involvement) => {
    setUnattended(next === 'hands_off');
    setAutoApprove(next !== 'every_step');
  };
  const gates: Record<string, [boolean, (on: boolean) => void]> = {
    reviewIntake: [reviewIntake, setReviewIntake],
    reviewTechSpec: [reviewTechSpec, setReviewTechSpec],
    reviewAcceptance: [reviewAcceptance, setReviewAcceptance],
    reviewPlan: [reviewPlan, setReviewPlan],
    reviewSprint: [reviewSprint, setReviewSprint],
    reviewRelease: [reviewRelease, setReviewRelease],
    reviewEscalation: [reviewEscalation, setReviewEscalation],
  };
  const gatesKept = Object.values(gates).filter(([on]) => on).length;
  const server = describeServer(health);
  // LR.32: whether the workers can run the agents' commands, said here rather than as a refusal at start.
  const [commands, setCommands] = useState<{ ready: boolean; reason: string } | null>(null);
  useEffect(() => {
    let live = true;
    api.get<{ ready: boolean; reason: string }>('/health/commands')
      .then((r) => live && setCommands(r.data)).catch(() => live && setCommands(null));
    return () => { live = false; };
  }, []);
  const commandsOff = commands !== null && commands.ready === false;
  const estimate = typicalTime(forecast[deliveryMode], criteriaCount);
  const unconfirmed = needsConfirmation && !largeConfirmed;
  const whyNotYet = !hasBrief ? 'Write the brief or add its documents to start.'
    : unconfirmed ? 'This brief is larger than what has been measured: confirm it above to start.'
    : paidUnconfirmed ? 'The frontier model is paid: confirm the spend under Model, or untick it, to start.' : null;
  const summary = [
    deliveryMode === 'fast' ? 'Fast' : 'Thorough',
    estimate || null,
    INVOLVEMENT.find((choice) => choice.id === involvement)?.title,
    useFrontierModel ? `local + frontier${frontier?.model ? ` (${frontier.model})` : ''}` : 'local model only',
    codebase || gitUrl.trim() ? 'from existing code' : null,
    internetLookups === 'when_stuck' ? null : internetLookups === 'off' ? 'no internet lookups' : 'internet lookups always',
  ].filter(Boolean).join(' · ');

  return (
    <div className="mx-auto w-full max-w-3xl mt-4 animate-fade-in pb-28">
      <header className="mb-6">
        <h1 className="text-2xl font-bold text-text-primary">{changeOf ? 'Request a change' : 'Start a new run'}</h1>
        {changeOf && (
          <p className="mt-1 text-sm text-text-secondary" data-testid="change-of">
            The new run starts from the product of run {changeOf.slice(0, 12)}; write the change you want as the brief.
          </p>
        )}
        <p className="mt-1 text-sm text-text-secondary">Describe what to build, choose how it runs, and start it.</p>
        {waiting.length > 0 && (
          <div role="status" className="mt-3 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-sm text-warning" data-testid="queue">
            {waiting.length} run{waiting.length === 1 ? ' waits' : 's wait'} for a worker, in this order; a run started now waits behind them:
            <ol className="mt-1 list-decimal pl-5">
              {waiting.map((run) => (
                <li key={run.run_id}>
                  <Link to={`/runs/${run.run_id}`} className="underline">{run.name || run.run_id.slice(0, 12)}</Link>, waiting {run.minutes} min
                </li>
              ))}
            </ol>
          </div>
        )}
        {holder && (
          <p role="status" className="mt-3 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-sm text-warning">
            The model serves one request at a time and {holder} is on it: a run started now waits for it to free the model.
          </p>
        )}
      </header>

      <form onSubmit={handleSubmit} className="glass-card-strong rounded-2xl p-6 sm:p-8 space-y-8">
        <Step n={1} title="What to build">
          <Textarea
            label="Write the brief"
            hint="Kept in this browser until a run starts. Documents can be added beside it or instead of it."
            rows={8}
            value={briefText}
            onChange={(event) => { setBriefText(event.target.value); keepDraft(event.target.value); briefChanged(); }}
            placeholder={'# What to build\n\n## Features\n- ...'}
          />
          <div
            className={`flex flex-wrap items-center gap-3 rounded-xl border-2 border-dashed px-4 py-3 text-sm transition-colors cursor-pointer ${
              isDragging ? 'border-primary bg-accent-soft' : files.length > 0 ? 'border-success/50 bg-success/5' : 'border-border hover:border-primary/50'
            }`}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            onClick={() => document.getElementById('file-upload')?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                document.getElementById('file-upload')?.click();
              }
            }}
          >
            <input id="file-upload" type="file" multiple className="hidden" accept=".md,.txt,.pdf,.docx" onChange={handleFileChange} />
            {files.length === 0 ? (
              <>
                <UploadCloud className="h-5 w-5 text-text-muted" />
                <span className="text-text-secondary"><span className="font-medium text-text-primary">Add documents</span> - drop them here or click. Markdown, PDF, TXT or DOCX, up to 10 MB each.</span>
              </>
            ) : (
              <>
                <FileText className="h-5 w-5 text-success" />
                <span className="flex-1 min-w-0 truncate text-text-primary">{files.map((f) => f.name).join(', ')}</span>
                <button type="button" className="text-danger hover:underline" onClick={(e) => { e.stopPropagation(); setFiles([]); briefChanged(); }}>Remove</button>
              </>
            )}
          </div>
          <CriteriaPreview onCount={setCriteriaCount} onFit={setFit} brief={[briefText, fileText].filter((part) => part.trim()).join('\n\n')} />
          {needsConfirmation && (
            <div role="group" aria-labelledby="large-brief" className="rounded-xl border border-danger/30 bg-danger/5 p-4 space-y-2" data-testid="large-brief-confirm">
              <h3 id="large-brief" className="text-sm font-semibold text-text-primary">
                This brief is larger than what has been measured to deliver
              </h3>
              <p className="text-sm text-text-secondary">
                {refusedForSize
                  ?? `Why: ${fit?.reasons.join('; ')}. The run is tried for at most ${fit?.budget_minutes} active minutes, and what was proven by then is delivered.`}
              </p>
              <Checkbox
                label="Start it anyway"
                hint="I understand it may end in a partial delivery. Splitting it into smaller briefs is more likely to deliver."
                checked={largeConfirmed}
                onChange={(e) => setLargeConfirmed(e.target.checked)}
              />
            </div>
          )}
          <Input
            label="Run name"
            aside={<span className="text-xs text-text-muted">optional</span>}
            hint="Tells this run from the others in the list. You can change it later."
            maxLength={80}
            value={runName}
            onChange={(e) => setRunName(e.target.value)}
            placeholder="e.g., checkout rewrite, second try"
          />
        </Step>

        <Step n={2} title="Delivery">
          <div className="flex flex-col sm:flex-row gap-3" role="radiogroup" aria-label="Delivery">
            {(['fast', 'thorough'] as const).map((choice) => (
              <Choice
                key={choice}
                id={`delivery-${choice}`}
                on={deliveryMode === choice}
                onPick={() => setDeliveryMode(choice)}
                title={choice === 'fast' ? 'Fast' : 'Thorough'}
                text={choice === 'fast'
                  ? 'One sprint for a small product: files written from the specification, checks run by the harness.'
                  : 'Every sprint planned, built, tested and reviewed in full.'}
                extra={typicalTime(forecast[choice], criteriaCount) || undefined}
              />
            ))}
          </div>
          <p className="text-xs text-text-muted">
            {criteriaCount
              ? 'Estimates are for a brief of this size, from the most recent runs of each kind here.'
              : 'Times are what recent runs of each kind took here; with a brief, they are for its size.'}
          </p>
        </Step>

        <Step n={3} title="Your involvement">
          <div className="flex flex-col gap-3 md:flex-row" role="radiogroup" aria-label="Your involvement">
            {INVOLVEMENT.map((choice) => (
              <Choice key={choice.id} id={`involvement-${choice.id}`} on={involvement === choice.id} onPick={() => chooseInvolvement(choice.id)} title={choice.title} text={choice.text} />
            ))}
          </div>
          {involvement !== 'hands_off' && (
            <details className="group rounded-xl border border-border bg-surface/50">
              <summary className="cursor-pointer list-none px-4 py-3 text-sm font-medium text-text-primary flex items-center justify-between">
                <span>Reviews the run stops for</span>
                <span className="text-xs font-normal text-text-muted">{gatesKept} of {GATES.length} on &middot; change</span>
              </summary>
              <div className="space-y-3 border-t border-border px-4 py-3">
                {GATES.map(([key, label, hint]) => (
                  <Checkbox key={key} label={label} hint={hint} checked={gates[key][0]} onChange={(e) => gates[key][1](e.target.checked)} />
                ))}
                <label htmlFor="approvalTimeout" className="block pt-1 text-sm text-text-primary">
                  Approve a waiting review automatically after
                  <input
                    id="approvalTimeout"
                    type="number"
                    min={1}
                    max={10080}
                    value={approvalTimeout}
                    onChange={(e) => setApprovalTimeout(e.target.value)}
                    placeholder="never"
                    className="mx-2 w-20 rounded-md border border-border bg-surface px-2 py-1 text-sm"
                  />
                  minutes
                  <span className="block text-xs text-text-muted mt-1">Blank waits for you however long it takes; the sprint plan goes on after 15 minutes.</span>
                </label>
              </div>
            </details>
          )}
          {involvement !== 'hands_off' && browserCanNotify() && (
            // LR.33: a run that stops for a person tells them, or a first run waits at its first review unseen.
            <Checkbox label="Tell me in this browser when the run needs me or finishes"
              hint="Asks the browser's permission once; turn it off any time from the bell."
              checked={notifyMe} onChange={(e) => setNotifyMe(e.target.checked)} />
          )}
        </Step>

        <Step n={4} title="Model" aside={<Link to="/settings?tab=models" className="text-sm font-medium text-primary hover:underline">Change in Settings</Link>}>
          <p className={`rounded-xl border border-border bg-surface px-4 py-3 text-sm ${server.tone === 'warn' ? 'text-warning' : 'text-text-secondary'}`}>{server.said}</p>
          {commandsOff && (
            <p className="mt-2 rounded-xl border border-danger/30 bg-danger-bg px-4 py-3 text-sm text-danger" data-testid="commands-off">
              The agents cannot run commands here, so a run would stop at once: {commands!.reason} Allow it in the
              server's settings (ALLOW_COMMAND_EXECUTION and SANDBOX_EXECUTION_MODE in .env; see the README), then reload.
            </p>
          )}
          <Checkbox
            label="Use the frontier model"
            hint="The specification, the reviews and escalated fixes run on the frontier model set in Settings. Off, every stage runs on the local model."
            checked={useFrontierModel}
            onChange={(e) => chooseFrontier(e.target.checked)}
          />
          {paidModel && (
            <div role="group" aria-labelledby="paid-model" className="rounded-xl border border-warning/40 bg-warning/5 p-4 space-y-2" data-testid="paid-model-confirm">
              <h3 id="paid-model" className="text-sm font-semibold text-text-primary">
                {frontier?.model ? `${frontier.model} is a paid model` : 'The frontier model may be a paid model'}
              </h3>
              <p className="text-sm text-text-secondary">
                {paidRefused ?? `${frontier?.model ? `${frontier.model} on ${frontier.provider}` : 'The frontier model set in Settings'} is billed for every request the specification, the reviews and escalated fixes send. ${ceilingWords(frontier?.ceiling_usd)}`}
              </p>
              <Checkbox
                label={`Spend on ${frontier?.model || 'the frontier model'} for this run`}
                hint="Asked for every run. Untick the frontier model above to run every stage on the local model at no cost."
                checked={paidConfirmed}
                onChange={(e) => setPaidConfirmed(e.target.checked)}
              />
            </div>
          )}
          {useFrontierModel && frontier && (
            frontier.problem ? (
              <p role="alert" className="text-xs text-warning">
                {frontier.problem} <Link to="/settings?tab=models" className="font-medium underline">Open the model settings</Link>
              </p>
            ) : (
              <p className="text-xs text-success">Ready: {frontier.model} on {frontier.provider} answers.</p>
            )
          )}
          <label htmlFor="internet-lookups" className="block pt-2 text-sm font-medium text-text-primary">
            Internet lookups
            <select
              id="internet-lookups"
              value={internetLookups}
              onChange={(e) => setInternetLookups(e.target.value as InternetLookups)}
              className="ml-2 rounded-md border border-border bg-surface px-2 py-1 text-sm font-normal"
            >
              {INTERNET_LOOKUPS.map(([id, title]) => <option key={id} value={id}>{title}</option>)}
            </select>
            <span className="block text-xs font-normal text-text-muted mt-1" data-testid="internet-lookups-help">
              {INTERNET_LOOKUPS.find(([id]) => id === internetLookups)?.[2]} Package registries and official
              documentation are read under every choice: that is how packages are installed and used.
            </span>
          </label>
          <Checkbox
            label="Product research for this run"
            hint="Before the intake, search the web for products of this kind - by the product's type only, never its names - and offer what they commonly have as cited suggestions the brief does not require. Only where the deployment has product research switched on."
            checked={internetLookups !== 'off' && productResearch}
            disabled={internetLookups === 'off'}
            onChange={(e) => setProductResearch(e.target.checked)}
          />
        </Step>

        <details className="rounded-xl border border-border bg-surface/50">
          <summary className="cursor-pointer list-none px-4 py-3 text-sm font-medium text-text-primary flex items-center gap-2">
            <FolderOpen className="h-4 w-4 text-text-muted" /> Advanced
            <span className="text-xs font-normal text-text-muted">existing code, workspace name, folder access</span>
          </summary>
          <div className="space-y-5 border-t border-border px-4 py-4">
            <div>
              <label htmlFor="codebase-upload" className="block text-sm font-medium text-text-primary mb-1">Start from existing code</label>
              <input
                id="codebase-upload"
                type="file"
                accept=".zip,.tar,.tar.gz,.tgz,.tar.bz2,.tbz2,.tar.xz"
                onChange={(event) => setCodebase(event.target.files?.[0] ?? null)}
                className="text-sm text-text-secondary"
              />
              <p className="text-xs text-text-muted mt-1">An archive of the repository; the run builds on it instead of starting empty.</p>
            </div>
            <div className="space-y-3">
              <Input
                label="Or clone a Git repository"
                hint="An HTTPS URL. The run builds on that code instead of starting empty."
                type="url"
                maxLength={2048}
                value={gitUrl}
                onChange={(e) => setGitUrl(e.target.value)}
                placeholder="https://github.com/owner/repository.git"
              />
              {gitUrl.trim() && (
                <>
                  <Input
                    label="Branch or tag"
                    aside={<span className="text-xs text-text-muted">optional</span>}
                    hint="Blank clones the repository's default branch."
                    maxLength={255}
                    value={gitRef}
                    onChange={(e) => setGitRef(e.target.value)}
                  />
                  <Input
                    label="Access token"
                    aside={<span className="text-xs text-text-muted">optional, for a private repository</span>}
                    hint="Used for this clone only: it is not kept with the run, written to any log, or shown again."
                    type="password"
                    autoComplete="off"
                    maxLength={512}
                    value={gitToken}
                    onChange={(e) => setGitToken(e.target.value)}
                  />
                  {pullRequestsOn && (
                    <Input
                      label="Token to open a pull request"
                      aside={<span className="text-xs text-text-muted">optional</span>}
                      hint="Needs to push a branch and open pull requests on this one repository. Used once to deliver the change, then deleted."
                      type="password"
                      autoComplete="off"
                      maxLength={512}
                      value={deliveryToken}
                      onChange={(e) => setDeliveryToken(e.target.value)}
                    />
                  )}
                </>
              )}
            </div>
            <Input
              label="Workspace name"
              hint="A label, not a path: every run has its own workspace on the server, and this makes it recognisable on disk."
              maxLength={48}
              value={workspaceLabel}
              onChange={(e) => setWorkspaceLabel(e.target.value)}
              placeholder="e.g., checkout-service"
            />
            <Checkbox
              label="Let agents work in subfolders of the workspace"
              hint="Off, they work in its root only."
              checked={allowSubdirectories}
              onChange={(e) => setAllowSubdirectories(e.target.checked)}
            />
          </div>
        </details>

        {/* What is about to start, with the one action, always in view. */}
        <div className="fixed inset-x-0 bottom-0 z-30 border-t border-border bg-surface/95 backdrop-blur">
          <div className="mx-auto flex max-w-3xl flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:gap-4">
            <div className="min-w-0 flex-1 text-sm">
              {error ? (
                <p role="alert" className="text-danger">{error}</p>
              ) : (
                <p className="truncate text-text-secondary" title={summary}>{whyNotYet ?? summary}</p>
              )}
            </div>
            <Button type="submit" variant="primary" disabled={!hasBrief || isUploading || commandsOff || unconfirmed || paidUnconfirmed} loading={isUploading} icon={<PlayCircle className="h-5 w-5" />} className="px-6 py-2.5 text-base">
              {isUploading ? 'Starting...' : 'Start Workflow Run'}
            </Button>
          </div>
        </div>
      </form>
    </div>
  );
};
