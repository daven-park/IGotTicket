package com.ticketing.game;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.dao.QueryTimeoutException;

import java.util.Optional;
import java.util.UUID;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class ChallengeGrantWorkerTest {
    private final ChallengeGrantOutbox outbox = mock(ChallengeGrantOutbox.class);
    private final CorePracticeClient core = mock(CorePracticeClient.class);
    private final ChallengeGrantWorker worker = new ChallengeGrantWorker(outbox, core);
    private final ChallengeGrantOutbox.Grant grant =
            new ChallengeGrantOutbox.Grant(72, 41, UUID.randomUUID(), 4, 1, UUID.randomUUID());

    @Test
    @DisplayName("GCTX-04 doesNotSendWhenClaimIsEmptyOrFails")
    void doesNotSendWhenClaimIsEmptyOrFails() {
        when(outbox.claim()).thenReturn(Optional.empty()).thenThrow(new QueryTimeoutException("fixture"));
        worker.tick();
        worker.tick();
        verifyNoInteractions(core);
    }

    @Test
    @DisplayName("GCTX-04 completesRetriesAndBlocksByFailureType")
    void completesRetriesAndBlocksByFailureType() {
        when(outbox.claim()).thenReturn(Optional.of(grant));
        when(outbox.block(grant)).thenReturn(true, false);
        when(core.grantChallenge(41, 72, 4, grant.submissionId().toString())).thenReturn(0)
                .thenThrow(new CorePracticeClient.BridgeUnavailable())
                .thenThrow(new CorePracticeClient.GrantRejected())
                .thenThrow(new CorePracticeClient.GrantRejected());

        worker.tick();
        verify(outbox).complete(grant, 0);
        worker.tick();
        verify(outbox).reschedule(grant);
        worker.tick();
        worker.tick();
        verify(outbox, org.mockito.Mockito.times(2)).block(grant);
    }
}
