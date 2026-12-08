
import sys
from pathlib import Path

# Add FRIDAY project root to Python import path.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.ai.providers.ollama_provider import OllamaProvider


def main():
    provider = OllamaProvider()

    print("Testing empty prompt validation...")

    try:
        provider.generate_response("")
    except ValueError as error:
        print(f"PASS: {error}")
    else:
        raise AssertionError("Empty prompt was not rejected.")

    print("\nTesting whitespace prompt validation...")

    try:
        provider.generate_response("   ")
    except ValueError as error:
        print(f"PASS: {error}")
    else:
        raise AssertionError("Whitespace prompt was not rejected.")

    print("\nAll validation checks passed.")


if __name__ == "__main__":
    main()
    