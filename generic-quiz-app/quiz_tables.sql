-- Quiz app tables, generic template v2 (do not edit; see README.md).
-- Replace {{QUIZ_CATALOG}} and {{QUIZ_SCHEMA}}, then run each statement once per catalog.
-- All courses share these tables; rows are separated by course_code and assessment ('pre' or 'post').

CREATE SCHEMA IF NOT EXISTS `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`
  COMMENT 'Live course quiz: question banks and participant results';

CREATE TABLE IF NOT EXISTS `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_questions (
  course_code STRING NOT NULL COMMENT 'Course short code, e.g. GENAI_DMAD (track and short code)',
  assessment STRING NOT NULL COMMENT 'pre or post',
  question_no INT NOT NULL COMMENT 'Question number within the bank, from 1',
  module STRING COMMENT 'Module, or Prereq - <area> for the Pre-Assessment',
  topic STRING,
  difficulty STRING COMMENT 'Easy, Medium or Hard',
  question_text STRING NOT NULL,
  option_1 STRING NOT NULL,
  option_2 STRING NOT NULL,
  option_3 STRING NOT NULL,
  option_4 STRING NOT NULL,
  correct_option INT NOT NULL COMMENT '1 to 4',
  explanation STRING,
  doc_url STRING COMMENT 'Documentation page the question is based on (Pre-Assessment)',
  time_seconds INT COMMENT 'Time in seconds from the Wayground workbook',
  source_file STRING COMMENT 'Workbook the row was loaded from',
  loaded_at TIMESTAMP
) COMMENT 'Quiz question master table: one row per question, pre and post, for every course';

CREATE TABLE IF NOT EXISTS `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_sessions (
  session_id STRING NOT NULL,
  course_code STRING,
  assessment STRING COMMENT 'pre or post',
  host_email STRING,
  num_questions INT,
  timer_seconds INT,
  started_at TIMESTAMP,
  ended_at TIMESTAMP,
  current_question_no INT COMMENT 'Question on screen now (position in the session); updated by the app on Next',
  current_question_text STRING,
  current_option_1 STRING,
  current_option_2 STRING,
  current_option_3 STRING,
  current_option_4 STRING,
  current_correct_option INT COMMENT '1 to 4',
  current_question_at TIMESTAMP
) COMMENT 'One row per live quiz session opened by a host';

-- Tables created by an earlier template version miss newer columns. Add only the ones that are missing:
-- ALTER TABLE quiz_responses ADD COLUMN participant_name STRING (after attempt_id), and on quiz_sessions
-- ADD COLUMNS (current_question_no INT, current_question_text STRING, current_option_1 STRING, current_option_2 STRING,
-- current_option_3 STRING, current_option_4 STRING, current_correct_option INT, current_question_at TIMESTAMP).

CREATE TABLE IF NOT EXISTS `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_attempts (
  attempt_id STRING NOT NULL,
  session_id STRING,
  course_code STRING,
  assessment STRING COMMENT 'pre or post',
  participant_name STRING COMMENT 'Name typed by the participant',
  joined_at TIMESTAMP,
  finished_at TIMESTAMP,
  num_questions INT,
  answered_count INT,
  correct_count INT,
  score INT
) COMMENT 'Participant results: one row per participant per session, written when the session ends';

CREATE TABLE IF NOT EXISTS `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_responses (
  response_id STRING NOT NULL,
  session_id STRING,
  attempt_id STRING,
  participant_name STRING COMMENT 'Name typed by the participant (lets the dashboard show live answers by name)',
  course_code STRING,
  assessment STRING COMMENT 'pre or post',
  question_no INT COMMENT 'Position in the session, from 1',
  question_text STRING,
  difficulty STRING,
  selected_option INT,
  correct_option INT,
  is_correct BOOLEAN,
  response_ms INT,
  points INT,
  answered_at TIMESTAMP
) COMMENT 'One row per answer given in a live session';

-- Views used by the dashboard (quiz_dashboard.template.json). They hold no data and are safe to re-run.

CREATE OR REPLACE VIEW `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.v_quiz_attempts COMMENT 'Participant results per attempt: cleaned names, accuracy, speed and score band' AS
SELECT course_code, session_id, assessment, participant, score, correct_count, num_questions, accuracy_pct, avg_response_s,
  CASE WHEN accuracy_pct >= 85 THEN '85-100%' WHEN accuracy_pct >= 70 THEN '70-84%' WHEN accuracy_pct >= 50 THEN '50-69%' ELSE '0-49%' END AS score_band, finished_at
FROM (SELECT a.course_code, a.session_id, a.assessment, initcap(lower(trim(a.participant_name))) AS participant, a.score, a.correct_count, a.num_questions,
  ROUND(100.0 * a.correct_count / NULLIF(a.num_questions, 0), 1) AS accuracy_pct, ROUND(r.avg_s, 1) AS avg_response_s, a.finished_at
  FROM `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_attempts a
  LEFT JOIN (SELECT attempt_id, AVG(response_ms) / 1000 AS avg_s FROM `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_responses GROUP BY attempt_id) r ON a.attempt_id = r.attempt_id);

CREATE OR REPLACE VIEW `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.v_quiz_participants COMMENT 'One row per participant: best Pre and Post result and the improvement' AS
WITH b AS (SELECT course_code, participant, assessment, MAX(accuracy_pct) AS acc, MAX(score) AS pts, MIN(avg_response_s) AS secs
  FROM `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.v_quiz_attempts GROUP BY course_code, participant, assessment)
SELECT course_code, participant,
  MAX(CASE WHEN assessment = 'pre' THEN acc END) AS pre_acc, MAX(CASE WHEN assessment = 'post' THEN acc END) AS post_acc,
  MAX(CASE WHEN assessment = 'pre' THEN pts END) AS pre_score, MAX(CASE WHEN assessment = 'post' THEN pts END) AS post_score,
  ROUND(MAX(CASE WHEN assessment = 'post' THEN acc END) - MAX(CASE WHEN assessment = 'pre' THEN acc END), 1) AS improvement,
  COALESCE(MAX(CASE WHEN assessment = 'pre' THEN pts END), 0) + COALESCE(MAX(CASE WHEN assessment = 'post' THEN pts END), 0) AS total_score
FROM b GROUP BY course_code, participant;

CREATE OR REPLACE VIEW `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.v_quiz_responses COMMENT 'One row per answer with cleaned participant name, result flag and seconds' AS
SELECT course_code, session_id, assessment, initcap(lower(trim(COALESCE(participant_name, attempt_id)))) AS participant, question_no, question_text, difficulty,
  selected_option, correct_option, CASE WHEN is_correct THEN 1 ELSE 0 END AS correct_flag, CASE WHEN is_correct THEN 'Correct' ELSE 'Wrong' END AS result,
  ROUND(response_ms / 1000.0, 1) AS response_s, points, answered_at
FROM `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_responses;

CREATE OR REPLACE VIEW `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.v_quiz_live COMMENT 'Answers of the most recent session of each course (the live session)' AS
SELECT r.*, s.num_questions AS session_questions FROM `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.v_quiz_responses r
JOIN (SELECT course_code, session_id, num_questions FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY course_code ORDER BY started_at DESC) AS rn
  FROM `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_sessions) WHERE rn = 1) s ON r.session_id = s.session_id;

CREATE OR REPLACE VIEW `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.v_quiz_live_question COMMENT 'Question on screen now in the most recent session of each course' AS
SELECT course_code, session_id, assessment, num_questions, current_question_no, current_question_text,
  current_option_1, current_option_2, current_option_3, current_option_4, current_correct_option, current_question_at, ended_at
FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY course_code ORDER BY started_at DESC) AS rn FROM `{{QUIZ_CATALOG}}`.`{{QUIZ_SCHEMA}}`.quiz_sessions)
WHERE rn = 1 AND current_question_no IS NOT NULL;
