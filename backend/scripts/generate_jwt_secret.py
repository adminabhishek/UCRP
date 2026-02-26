import secrets


def main() -> None:
    # 64 bytes -> 128 hex chars; safe for HS256 secret usage.
    print(secrets.token_hex(64))


if __name__ == "__main__":
    main()
