package com.ticketing.game;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class ChallengeGrantWorker {
    private static final Logger log = LoggerFactory.getLogger(ChallengeGrantWorker.class);
    private final ChallengeGrantOutbox outbox;
    private final CorePracticeClient core;

    ChallengeGrantWorker(ChallengeGrantOutbox outbox, CorePracticeClient core) {
        this.outbox = outbox;
        this.core = core;
    }

    @Scheduled(fixedDelayString = "${practice.grant.poll-delay-ms:500}",
            initialDelayString = "${practice.grant.poll-delay-ms:500}")
    void tick() {
        try {
            outbox.claim().ifPresent(this::settle);
        } catch (DataAccessException error) {
            log.warn("Challenge grant worker database failure");
        }
    }

    private void settle(ChallengeGrantOutbox.Grant grant) {
        try {
            int amount = core.grantChallenge(grant.userId(), grant.resultId(), grant.reachedRound(),
                    grant.submissionId().toString());
            outbox.complete(grant, amount);
        } catch (CorePracticeClient.GrantRejected error) {
            if (outbox.block(grant)) log.warn("Challenge grant blocked by the core contract");
        } catch (CorePracticeClient.BridgeUnavailable error) {
            outbox.reschedule(grant);
        }
    }
}
