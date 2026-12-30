from scripts.record_run import summarize


def test_run_succeeds_when_every_pipeline_task_succeeded():
    states = {"extract_to_s3": "success", "dbt_build": "success", "record_run": "running"}

    assert summarize(states) == ("SUCCESS", None)


def test_failed_run_names_the_task_that_failed_not_the_blocked_ones():
    states = {
        "dbt_build": "upstream_failed",
        "extract_to_s3": "success",
        "load_to_snowflake": "upstream_failed",
        "record_run": "running",
        "verify_landing": "failed",
    }

    assert summarize(states) == ("FAILED", "verify_landing")


def test_run_without_known_task_states_is_not_a_success():
    assert summarize({"record_run": "running"}) == ("FAILED", None)
