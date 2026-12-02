"""Generate local sandbox secrets once. Never print secrets or replace a file."""
from pathlib import Path
import secrets


def main():
    path = Path(__file__).with_name('.env')
    try:
        with path.open('x', encoding='utf-8') as stream:
            stream.write('PORTAL_CASHIER_KEY=' + secrets.token_urlsafe(32) + '\n')
            stream.write('PAYMENT_WEBHOOK_SECRET=' + secrets.token_urlsafe(32) + '\n')
    except FileExistsError:
        print('Existing .env retained. No settings were changed.')
    else:
        print('Created booking_portal/.env. Open it locally for the cashier key; keep it out of Git.')


if __name__ == '__main__':
    main()
