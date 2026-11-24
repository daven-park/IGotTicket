CREATE INDEX idx_practice_best_ranking
    ON practice_best (mode, site_id, venue_id, reached_round DESC, total_ms ASC, user_id ASC);
