# NeYapsam: mobil uygulama

Expo (React Native, TypeScript) ile yazılmış istemci. Projenin genel açıklaması, mimarisi ve kurulumu için [ana README](../README.md) dosyasına bak.

```powershell
npm install
copy .env.example .env      # EXPO_PUBLIC_API_URL = bilgisayarının ağdaki IP adresi
npx expo start              # QR kodu Expo Go ile okut
```

Kontroller:

```powershell
npx tsc --noEmit            # tip kontrolü
npx expo lint               # lint
```
