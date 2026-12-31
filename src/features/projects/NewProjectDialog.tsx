/**
 * Starting a new project, with or without a model writing the music.
 *
 * One form, two builders. The **Generate for me** toggle decides only which of
 * music_lib's two builders runs over the same draft:
 * `buildGenerateScoreRequest` reads the prompt half and produces a job request,
 * `buildNewProjectScore` ignores it and produces an empty score with the chosen
 * instrumentation. `GenerateScoreRequestDraft` is assignable to
 * `NewProjectDraft`, which is what lets one piece of state feed both — two
 * drafts would be two shapes to keep in step for no gain.
 *
 * Off is the default, because this is New Project: a blank score with the right
 * instruments is the ordinary way to start one. Off hides the whole AI half —
 * prompt, presets, style, mood, complexity, model and the credit line — so
 * there is one rule to learn rather than an exception. Instrumentation and
 * everything below it stays in both modes.
 *
 * **The Style picker goes with the AI half, and it costs something.** Choosing
 * a style also *fills* the form from `GENERATE_SCORE_STYLE_PRESETS` — ensemble,
 * tempo, bars, meter — which is the fastest way to start a country project
 * whether or not a model writes the notes. Keeping it visible in blank mode
 * would have been the one exception to "everything above Instrumentation is
 * the AI half", and a rule with one exception is a rule nobody can apply.
 *
 * It emits a `NewProjectSubmission` rather than a request: the dashboard turns
 * that into a project on the server, and the native app's File menu turns the
 * same thing into a local document.
 *
 * Two fields spec §21's prose lists alongside these ("candidate count",
 * "seed") no longer apply: whole-score generation adopts exactly one
 * committed score (`GenerateScoreRequest` has no candidateCount; the
 * RegenerationPanel is where a real candidateCount lives), and the seed
 * concept died with the deterministic mock provider — real AI generation
 * (music_api/OpenAI) is not seedable. Both are documented as known
 * limitations in docs/architecture.md.
 *
 * The fields themselves — title, the AI half (prompt, presets, style, mood,
 * complexity, model, lyrics), instrumentation, bars / duration / tempo, key,
 * mode and meter — are `@sudobility/music_ui`'s `ScoreSetupFields`, the one
 * form the React Native apps draw too. This file keeps what is this app's:
 * the modal, the draft's reducer, the credit gate with its switch and
 * refusal line (which links to this app's `/credits` route), the model list,
 * and the submission.
 */
import { useEffect, useReducer } from 'react';
import { useTranslation } from 'react-i18next';
import { LocalizedLink } from '@/components/layout/LocalizedLink';
import { useBalance } from '@sudobility/consumables_client';
import { useMusicHookContext, useSignedIn, useSiteAdmin } from '@/app/AuthContext';
import { FormModal, Switch } from '@sudobility/components';
import { ScoreSetupFields } from '@sudobility/music_ui';
import {
  initialNewProjectDraft,
  newProjectCreditState,
  newProjectDefaultTitleKey,
  newProjectSubmission,
  reduceNewProjectDraft,
  type NewProjectDraftAction,
  type NewProjectFormDraft,
  type NewProjectSubmission,
  useGenerationProviders,
  type EditorStoreApi,
} from '@/app-library';
import { useAppStore } from '@/app-library';

export type NewProjectDialogProps = {
  open: boolean;
  onClose: () => void;
  /**
   * Receives what was asked for; the caller decides where it lands.
   *
   * A discriminated result rather than a request, because the same form backs a
   * server project here and a local document on the native side.
   */
  onSubmit: (submission: NewProjectSubmission) => void;
  /** True while the project is being created, to disable the CTA. */
  submitting?: boolean;
  store?: EditorStoreApi;
};

/**
 * The shared reducer with its randomness left at the default. `useReducer`
 * passes exactly two arguments, and `reduceNewProjectDraft`'s optional third
 * (the `rng` a test pins) does not fit React's reducer type as it stands.
 */
function reduceDraft(
  draft: NewProjectFormDraft,
  action: NewProjectDraftAction,
): NewProjectFormDraft {
  return reduceNewProjectDraft(draft, action);
}

export function NewProjectDialog({
  open,
  onClose,
  onSubmit,
  submitting = false,
  store = useAppStore,
}: NewProjectDialogProps) {
  const { t, i18n } = useTranslation();
  const { providers, selected, setSelected } = useGenerationProviders(store);
  /*
    The whole form is one draft, and every rule that changes it is music_lib's
    (`reduceNewProjectDraft`): choosing a style fills the roster, tempo, bars
    and key; turning generation on adds a singer and off takes back exactly that
    one, tracked by entry id inside the draft rather than in a ref beside it;
    bars, tempo, meter and duration keep each other in step. The native sheet
    runs the same reducer, which is what stopped the two forms disagreeing about
    what a salsa is. This component only draws the draft and dispatches.
  */
  // Open the lyric language on the reader's working language — a Chinese UI
  // writes Chinese words by default, where undefined would mean English
  // regardless; the reader can still change it below.
  const [storedDraft, dispatch] = useReducer(reduceDraft, undefined, () => ({
    ...initialNewProjectDraft(),
    lyricsLanguage: (i18n.language.startsWith('zh') ? 'zh' : 'en') as 'en' | 'zh',
  }));
  useEffect(() => {
    if (open && storedDraft.variant !== selected) {
      dispatch({ type: 'setVariant', variant: selected });
    }
  }, [open, selected, storedDraft.variant]);
  const musicContext = useMusicHookContext();

  /*
    Every credit rule is music_lib's (`newProjectCreditState`): whether the
    switch may be used, whether Create is refused, what the generation is quoted
    at and which sentence explains a refusal. This component asks once a render
    and draws the answer.
  */
  const signedIn = useSignedIn();
  const { balance } = useBalance();
  const siteAdmin = useSiteAdmin();
  const credit = newProjectCreditState(storedDraft, { signedIn, balance, siteAdmin, submitting });
  const { generating } = credit;
  /*
    The draft as the form treats it. A draft left switched on stops generating
    the moment the switch becomes unavailable (the balance fell below zero, the
    session ended), so the AI half, the title, the lyrics and the submission
    all follow `generating` rather than the stored flag — otherwise Create would
    send a generation request the switch says is not on offer.
  */
  const draft: NewProjectFormDraft =
    generating === storedDraft.generating ? storedDraft : { ...storedDraft, generating };

  // The placeholder *and* the fallback name — see `newProjectDefaultTitleKey`.
  const defaultTitle = t(newProjectDefaultTitleKey(draft));

  /**
   * Bars times instruments: what the server bills, and "about" because the
   * charge counts what the model actually produced, which is never more.
   */
  const estimatedCredits = credit.estimate;
  const { canCreate } = credit;
  /** Spending or holding more credits is the way out of these two refusals. */
  const offerBuyCredits =
    credit.generationBlock === 'negativeBalance' || credit.createBlock === 'insufficientCredits';

  const handleCreate = (): void => {
    if (!canCreate || submitting) return;
    const submission = newProjectSubmission(draft, defaultTitle);
    if (submission) onSubmit(submission);
  };

  return (
    <FormModal
      open={open}
      title={t('newProject.title')}
      onClose={onClose}
      size="large"
      closeAriaLabel={t('common.closeDialog')}
      actions={[
        { label: t('common.cancel'), onClick: onClose, variant: 'ghost' },
        {
          label: t('dashboard.create'),
          onClick: handleCreate,
          variant: 'primary',
          disabled: !canCreate,
          loading: submitting,
          loadingLabel: t('common.creating'),
        },
      ]}
    >
      <ScoreSetupFields
        draft={draft}
        dispatch={dispatch}
        serverContext={musicContext}
        estimatedCredits={estimatedCredits}
        model={{ options: providers, onChange: setSelected }}
        generateToggle={
          <>
            {/* Under the Title, because it is the next thing you decide: whether
                anything is written for you, or you get the staves and write it
                yourself. Everything above Instrumentation belongs to the AI half
                and appears with it; everything below stays in both modes. */}
            <label className="flex items-center gap-3">
              <Switch
                checked={generating}
                onCheckedChange={(next) => dispatch({ type: 'setGenerating', generating: next })}
                disabled={!credit.generationAvailable}
                aria-label={t('newProject.generateForMe')}
              />
              <span className="flex flex-col">
                <span className="text-sm text-foreground">{t('newProject.generateForMe')}</span>
                <span className="text-xs text-muted-foreground">
                  {t('newProject.generateForMeHint')}
                </span>
              </span>
            </label>

            {/* Why the switch or Create is refused, in words: a control that is
                merely greyed out says nothing about what would make it work. Shown
                outside the AI half, since a disabled switch leaves that collapsed. */}
            {credit.messageKey ? (
              <p className="text-sm text-muted-foreground" role="status">
                {t(credit.messageKey, credit.messageValues)}
                {offerBuyCredits ? (
                  <>
                    {' '}
                    <LocalizedLink to="/credits" className="underline">
                      {t('newProject.buyCredits')}
                    </LocalizedLink>
                  </>
                ) : null}
              </p>
            ) : null}
          </>
        }
      />
    </FormModal>
  );
}
