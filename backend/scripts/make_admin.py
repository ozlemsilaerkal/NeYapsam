"""Bir hesaba admin yetkisi verir ya da geri alır.

Bu yetki bilerek API'den verilemez: sadece sunucunun bulunduğu bilgisayarda bu komutla.
Böylece kimse uygulama üzerinden kendini admin yapamaz.

Çalıştırma (backend klasöründe, sanal ortam aktifken):
    python -m scripts.make_admin ornek@eposta.com           # admin yap
    python -m scripts.make_admin ornek@eposta.com --remove  # yetkiyi geri al
"""

import argparse

from sqlmodel import Session, select

from app.database import create_db_and_tables, engine
from app.models import User


def main() -> None:
    parser = argparse.ArgumentParser(description="Hesaba admin yetkisi ver / geri al")
    parser.add_argument("email")
    parser.add_argument("--remove", action="store_true", help="admin yetkisini geri al")
    args = parser.parse_args()

    create_db_and_tables()
    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == args.email.strip().lower())).first()
        if user is None:
            raise SystemExit(f"Bu e-postayla kayıtlı hesap yok: {args.email}. Önce uygulamadan kayıt ol.")
        user.is_admin = not args.remove
        # Yetki değişince eski oturumlar kapansın; uygulamada tekrar giriş yapınca yeni yetki geçerli olur
        user.token_version += 1
        session.add(user)
        session.commit()
        state = "artık admin" if user.is_admin else "artık admin değil"
        print(f"{user.display_name} ({user.email}) {state}. Uygulamada tekrar giriş yap.")


if __name__ == "__main__":
    main()
