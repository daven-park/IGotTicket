ALTER TABLE practice_result
    DROP CONSTRAINT practice_result_mode_check,
    ADD CONSTRAINT practice_result_mode_check CHECK (mode IN ('practice', 'challenge', 'quick-click'));

ALTER TABLE practice_best
    DROP CONSTRAINT practice_best_mode_check,
    ADD CONSTRAINT practice_best_mode_check CHECK (mode IN ('practice', 'challenge', 'quick-click'));
