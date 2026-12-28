/**
 * The credit store: balance, what a credit buys, and the packages on offer.
 *
 * Presentation comes from `@sudobility/consumables_pages`; this file supplies
 * the data and the copy, so the shared component is not forked for one app.
 *
 * The unit is a *credit*, explained in measures rather than renamed to one.
 * `music_api` bills per track-measure (`creditsForTrackMeasures`): a four-bar
 * quartet is sixteen credits, not four. Calling a credit a "measure" would
 * understate every multi-instrument score fourfold on the one screen where
 * being wrong costs the reader money, so the copy says what a credit actually
 * writes — one bar, for one instrument.
 *
 * **Redeeming a coupon is on this page, under the store.** It was a page of
 * its own, a link away, which made the one way to get credits without paying
 * the hardest one to find. It is the same question as the store above it —
 * how do I get more — so it is asked in the same place.
 */
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';
import { Card, Section, Stack, Text } from '@sudobility/components';
import { useCurrentEntityOptional } from '@sudobility/entity_client';
import { CreditStore } from '@/features/credits/CreditStore';
import { CreditCouponsPage } from '@/features/credits/CreditCouponsPage';

export function CreditsPage() {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const requestedWorkspace = params.get('workspace');
  const selection = useCurrentEntityOptional();
  const canSelect = selection?.entities.some((entity) => entity.id === requestedWorkspace);
  const selectById = selection?.selectEntityById;
  const currentWorkspace = selection?.currentEntityId;

  useEffect(() => {
    if (requestedWorkspace && canSelect && requestedWorkspace !== currentWorkspace) {
      selectById?.(requestedWorkspace);
    }
  }, [canSelect, currentWorkspace, requestedWorkspace, selectById]);

  if (requestedWorkspace && requestedWorkspace !== currentWorkspace) {
    return (
      <Section spacing="xl" className="mx-auto max-w-3xl">
        <div role="status">
          <Text>
            {selection?.isLoading || canSelect
              ? t('common.loading')
              : t(
                  'credits.workspaceUnavailable',
                  'Sign in with a Moosiac account that has access to this workspace to buy credits for it.',
                )}
          </Text>
        </div>
      </Section>
    );
  }

  return (
    <Section spacing="xl" className="mx-auto max-w-3xl">
      <Stack direction="vertical" spacing="lg">
        {/* What a credit is, above the store: the balance is meaningless
            without it, and the Generate dialog quotes bars × instruments. */}
        <Card variant="bordered" padding="md">
          <Stack direction="vertical" spacing="xs">
            <Text weight="medium">{t('credits.whatIsACredit')}</Text>
            <Text size="sm" color="muted">
              {t('credits.explanation')}
            </Text>
            <Text size="sm" color="muted">
              {t('credits.rate')}
            </Text>
          </Stack>
        </Card>

        <CreditStore />
        <section aria-label={t('dashboard.redeemCoupon')}>
          <CreditCouponsPage />
        </section>
      </Stack>
    </Section>
  );
}
