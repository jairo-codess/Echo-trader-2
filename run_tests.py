
# run_tests.py
# Run ECHO automated safety tests

import unittest


def main():
    print("\nECHO AUTOMATED SAFETY TESTS")
    print("=" * 40)

    loader = unittest.TestLoader()
    suite = loader.discover(
        start_dir="tests",
        pattern="test_*.py"
    )

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print("\n" + "=" * 40)
    print("TESTS RUN:", result.testsRun)
    print("FAILURES:", len(result.failures))
    print("ERRORS:", len(result.errors))

    if result.wasSuccessful():
        print("RESULT: ALL TESTS PASSED")
        return 0

    print("RESULT: TESTS NEED ATTENTION")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
