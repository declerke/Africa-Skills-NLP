"""
Tests for role_classifier module — rule-based fallback and output validation.
"""

import pytest
from unittest.mock import patch
import os

from src.role_classifier import (
    _rule_based_classify,
    classify_role,
    ROLE_LABELS,
    classify_roles_batch,
)


# ── ROLE_LABELS taxonomy ──────────────────────────────────────────────────────

class TestRoleLabels:
    def test_has_ten_labels(self):
        assert len(ROLE_LABELS) == 10

    def test_data_engineer_present(self):
        assert "Data Engineer" in ROLE_LABELS

    def test_other_present(self):
        assert "Other" in ROLE_LABELS

    def test_all_labels_non_empty(self):
        for label in ROLE_LABELS:
            assert label and len(label) > 0


# ── _rule_based_classify ──────────────────────────────────────────────────────

class TestRuleBasedClassify:
    def test_data_engineer(self):
        label, score = _rule_based_classify("Data Engineer", "ETL pipelines, Airflow, dbt")
        assert label == "Data Engineer"
        assert 0 < score <= 1.0

    def test_devops(self):
        label, score = _rule_based_classify("DevOps Engineer", "Kubernetes Terraform CI/CD")
        assert label == "DevOps Engineer"

    def test_frontend(self):
        label, score = _rule_based_classify("Frontend Developer", "React Angular Vue")
        assert label == "Frontend Developer"

    def test_full_stack(self):
        label, score = _rule_based_classify("Full Stack Developer", "Node.js React PostgreSQL")
        assert label == "Full Stack Developer"

    def test_data_scientist(self):
        label, score = _rule_based_classify("Data Scientist", "machine learning modelling Python")
        assert label == "Data Scientist"

    def test_fallback_to_other(self):
        label, score = _rule_based_classify("Office Manager", "organising meetings")
        assert label == "Other"
        assert score == 0.50


# ── classify_role (with SKIP_ZERO_SHOT) ──────────────────────────────────────

class TestClassifyRole:
    def setup_method(self):
        os.environ["SKIP_ZERO_SHOT"] = "1"

    def teardown_method(self):
        os.environ.pop("SKIP_ZERO_SHOT", None)

    def test_returns_tuple(self):
        result = classify_role("Backend Developer", "Django REST API")
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_label_in_valid_set(self):
        label, score = classify_role("Machine Learning Engineer", "PyTorch TensorFlow")
        assert label in ROLE_LABELS

    def test_score_between_zero_one(self):
        _, score = classify_role("Data Analyst", "Power BI Tableau SQL")
        assert 0.0 <= score <= 1.0

    def test_empty_description_handled(self):
        label, score = classify_role("Software Engineer", "")
        assert label in ROLE_LABELS


# ── classify_roles_batch ──────────────────────────────────────────────────────

class TestClassifyRolesBatch:
    def setup_method(self):
        os.environ["SKIP_ZERO_SHOT"] = "1"

    def teardown_method(self):
        os.environ.pop("SKIP_ZERO_SHOT", None)

    def test_output_length_matches_input(self):
        jobs = [
            (1, "Data Engineer", "Airflow Kafka dbt"),
            (2, "Frontend Developer", "React TypeScript"),
            (3, "Cloud Architect", "AWS GCP Azure"),
        ]
        results = classify_roles_batch(jobs)
        assert len(results) == 3

    def test_all_labels_valid(self):
        jobs = [(i, f"Title {i}", f"desc {i}") for i in range(5)]
        results = classify_roles_batch(jobs)
        for _, label, score in results:
            assert label in ROLE_LABELS
            assert 0.0 <= score <= 1.0

    def test_job_ids_preserved(self):
        jobs = [(42, "ML Engineer", "PyTorch deep learning"), (99, "DevOps", "k8s helm")]
        results = classify_roles_batch(jobs)
        ids = [r[0] for r in results]
        assert ids == [42, 99]
