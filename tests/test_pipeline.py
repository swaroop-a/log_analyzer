"""
Full pipeline tests for the AI Log Analyzer.

Run with: python -m pytest tests/test_pipeline.py -v
      or: python tests/test_pipeline.py
"""

from __future__ import annotations

import sys
import os
import unittest

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------
# Unit: log splitter
# ---------------------------------------------------------------------------

class TestLogSplitter(unittest.TestCase):
    def test_split_multiple_tracebacks(self):
        from input.log_splitter import split_logs
        raw = (
            "Traceback (most recent call last):\n  File 'a.py', line 1\nKeyError: 'x'\n\n"
            "Traceback (most recent call last):\n  File 'b.py', line 5\nValueError: bad\n"
        )
        chunks = split_logs(raw)
        self.assertEqual(len(chunks), 2)

    def test_single_error(self):
        from input.log_splitter import split_logs
        raw = "Traceback (most recent call last):\n  File 'x.py', line 3\nTypeError: oops"
        chunks = split_logs(raw)
        self.assertEqual(len(chunks), 1)

    def test_empty_input(self):
        from input.log_splitter import split_logs
        self.assertEqual(split_logs(""), [])
        self.assertEqual(split_logs("   "), [])


# ---------------------------------------------------------------------------
# Unit: log parser
# ---------------------------------------------------------------------------

class TestLogParser(unittest.TestCase):
    def _chunk(self):
        return (
            "2024-01-15 10:23:45.123 | ERROR | app:get_user:15 - Error\n"
            "Traceback (most recent call last):\n"
            '  File "sample_data/buggy_app.py", line 15, in get_user\n'
            "    return self.db[user_id]\n"
            "KeyError: 42\n"
        )

    def test_error_type_extracted(self):
        from parser.log_parser import parse_log_chunk
        p = parse_log_chunk(self._chunk())
        self.assertEqual(p.error_type, "KeyError")

    def test_file_extracted(self):
        from parser.log_parser import parse_log_chunk
        p = parse_log_chunk(self._chunk())
        self.assertIn("buggy_app.py", p.file)

    def test_line_extracted(self):
        from parser.log_parser import parse_log_chunk
        p = parse_log_chunk(self._chunk())
        self.assertEqual(p.line, 15)

    def test_stack_trace_non_empty(self):
        from parser.log_parser import parse_log_chunk
        p = parse_log_chunk(self._chunk())
        self.assertTrue(len(p.stack_trace) > 0)


# ---------------------------------------------------------------------------
# Unit: error filter
# ---------------------------------------------------------------------------

class TestErrorFilter(unittest.TestCase):
    def _make_error(self, etype: str):
        from parser.log_parser import ParsedError
        return ParsedError(error_type=etype, message="test")

    def test_no_filter_passes_all(self):
        from filters.error_filter import filter_errors
        self.assertTrue(filter_errors(self._make_error("KeyError"), None))

    def test_matching_filter(self):
        from filters.error_filter import filter_errors
        self.assertTrue(filter_errors(self._make_error("KeyError"), ["KeyError"]))

    def test_non_matching_filter(self):
        from filters.error_filter import filter_errors
        self.assertFalse(filter_errors(self._make_error("ValueError"), ["KeyError"]))

    def test_case_insensitive(self):
        from filters.error_filter import filter_errors
        self.assertTrue(filter_errors(self._make_error("KeyError"), ["keyerror"]))


# ---------------------------------------------------------------------------
# Unit: error classifier
# ---------------------------------------------------------------------------

class TestErrorClassifier(unittest.TestCase):
    def _make_error(self, etype: str, file: str = "", line: int = 0):
        from parser.log_parser import ParsedError
        return ParsedError(error_type=etype, file=file, line=line)

    def test_needs_code_with_file_line(self):
        from intelligence.error_classifier import needs_codebase_access
        e = self._make_error("KeyError", file="app.py", line=10)
        self.assertTrue(needs_codebase_access(e))

    def test_env_level_skipped(self):
        from intelligence.error_classifier import needs_codebase_access
        e = self._make_error("MemoryError")
        self.assertFalse(needs_codebase_access(e))

    def test_known_type_needs_code(self):
        from intelligence.error_classifier import needs_codebase_access
        e = self._make_error("AttributeError")
        self.assertTrue(needs_codebase_access(e))


# ---------------------------------------------------------------------------
# Unit: cache manager
# ---------------------------------------------------------------------------

class TestCacheManager(unittest.TestCase):
    def test_signature_deterministic(self):
        from cache.cache_manager import generate_error_signature
        s1 = generate_error_signature("KeyError", "missing key", "code")
        s2 = generate_error_signature("KeyError", "missing key", "code")
        self.assertEqual(s1, s2)

    def test_signature_differs_by_type(self):
        from cache.cache_manager import generate_error_signature
        s1 = generate_error_signature("KeyError", "msg", "code")
        s2 = generate_error_signature("ValueError", "msg", "code")
        self.assertNotEqual(s1, s2)

    def test_is_fix_applied_true(self):
        from cache.cache_manager import is_fix_applied
        file_content = "x = data.get('key', None)\n"
        fix = "x = data.get('key', None)"
        self.assertTrue(is_fix_applied(file_content, fix))

    def test_is_fix_applied_false(self):
        from cache.cache_manager import is_fix_applied
        file_content = "x = data['key']\n"
        fix = "x = data.get('key', None)"
        self.assertFalse(is_fix_applied(file_content, fix))


# ---------------------------------------------------------------------------
# Unit: safety checker
# ---------------------------------------------------------------------------

class TestSafetyChecker(unittest.TestCase):
    def test_safe_code_passes(self):
        from safety.safety_checker import is_safe
        ok, reason = is_safe("x = data.get('key', default_value)")
        self.assertTrue(ok)
        self.assertEqual(reason, "")

    def test_eval_rejected(self):
        from safety.safety_checker import is_safe
        ok, reason = is_safe("result = eval(user_input)")
        self.assertFalse(ok)

    def test_bypass_rejected(self):
        from safety.safety_checker import is_safe
        ok, reason = is_safe("# bypass authentication check")
        self.assertFalse(ok)

    def test_os_system_rejected(self):
        from safety.safety_checker import is_safe
        ok, reason = is_safe("os.system('rm -rf /')")
        self.assertFalse(ok)


# ---------------------------------------------------------------------------
# Unit: AST utils
# ---------------------------------------------------------------------------

class TestASTUtils(unittest.TestCase):
    _SOURCE = '''
class MyClass:
    def my_method(self):
        x = 1
        y = x + 2
        return y

def standalone():
    pass
'''

    def test_find_enclosing_function(self):
        import ast
        from utils.ast_utils import find_enclosing_function
        tree = ast.parse(self._SOURCE)
        fn = find_enclosing_function(tree, 4)
        self.assertIsNotNone(fn)
        self.assertEqual(fn.name, "my_method")

    def test_find_enclosing_class(self):
        import ast
        from utils.ast_utils import find_enclosing_class
        tree = ast.parse(self._SOURCE)
        cls = find_enclosing_class(tree, 4)
        self.assertIsNotNone(cls)
        self.assertEqual(cls.name, "MyClass")


# ---------------------------------------------------------------------------
# Integration: full pipeline with MockClient
# ---------------------------------------------------------------------------

class TestFullPipeline(unittest.TestCase):
    def _make_parsed_error(self):
        from parser.log_parser import ParsedError
        return ParsedError(
            error_type="KeyError",
            message="'user_id'",
            file="sample_data/buggy_app.py",
            line=15,
            stack_trace=["Traceback:", "  File buggy_app.py line 15", "KeyError: 'user_id'"],
        )

    def test_pipeline_returns_output(self):
        from graph import run_pipeline
        from llm.llm_client import MockClient
        error = self._make_parsed_error()
        result = run_pipeline(error, llm=MockClient())
        self.assertIn("error", result)
        self.assertIn("fix", result)
        self.assertIn("confidence", result)

    def test_pipeline_output_structure(self):
        from graph import run_pipeline
        from llm.llm_client import MockClient
        error = self._make_parsed_error()
        result = run_pipeline(error, llm=MockClient())
        required_keys = {"error", "file", "line", "root_cause", "fix", "diff", "confidence", "risk"}
        for key in required_keys:
            self.assertIn(key, result, f"Missing key: {key}")

    def test_pipeline_with_filter(self):
        """Ensure that filtered errors are not processed."""
        from parser.log_parser import ParsedError
        from filters.error_filter import filter_errors
        error = ParsedError(error_type="ValueError", message="bad value")
        self.assertFalse(filter_errors(error, ["KeyError"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
