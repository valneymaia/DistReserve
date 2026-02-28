# DistReserve

Projeto de portfólio em **Sistemas Distribuídos**: agendamento concorrente de recursos (consultório/sala) com prevenção de **double booking**, usando RPC, descoberta de serviço e tolerância a falhas.

## Visão geral

No DistReserve, múltiplos usuários tentam reservar o mesmo horário simultaneamente.
A aplicação garante consistência e retorna conflito controlado quando o slot já foi preenchido.

- **Comunicação**: XML-RPC
- **Middleware cliente**: descoberta dinâmica (registry), retries automáticos, circuit breaker
- **Servidor**: multithread + lógica transacional
- **Persistência**: SQLite com migração inicial automática
- **UI**: web em português-BR com agenda por data e horário
- **Auditoria**: relógio lógico de Lamport

---

## Arquitetura

```text
[Web UI Flask] --> [Middleware Cliente]
                      |  - discover no registry
                      |  - retry/backoff
                      |  - circuit breaker
                      v
                [Booking Server RPC (multithread)] --> [SQLite]
                      ^
                      | heartbeat TTL
                [Registry RPC]
```

### Camadas

1. **Apresentação**: `web/` (Flask + HTML/CSS)
2. **Negócio**: `server/booking_service.py`
3. **Persistência**: `server/db.py` (SQLite)

### Transparências de SD atendidas

- **Localização**: cliente chama middleware, que descobre endpoint em runtime.
- **Acesso**: UI não usa socket direto, apenas middleware RPC.
- **Falhas**: retries + circuit breaker no cliente.

---

## Estrutura de pastas

```text
DistReserve/
  client/
    middleware.py
  common/
    config.py
    lamport.py
    time_slots.py
  registry/
    registry_server.py
  server/
    booking_service.py
    db.py
    rpc_server.py
  web/
    app.py
    templates/index.html
    static/style.css
  scripts/
    run_registry.py
    run_server.py
    run_server_backup.py
    run_web.py
    run_simulation.py
    start_registry.ps1
    start_server.ps1
    start_server_backup.ps1
    start_web.ps1
    run_simulation.ps1
  tests/
    test_booking_unit.py
    test_concurrency.py
  requirements.txt
  .gitignore
```

---

## Como rodar no Windows (PowerShell)

## 1) Preparar ambiente

```powershell
cd C:\Users\W10\Desktop\SD2\DistReserve
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2) Subir componentes (3 terminais)

### Terminal A - Registry

```powershell
.\scripts\start_registry.ps1
```

### Terminal B - Servidor de negócio RPC

```powershell
.\scripts\start_server.ps1
```

### Terminal C - Servidor de backup RPC

```powershell
.\scripts\start_server_backup.ps1
```

### Terminal D - Web UI

```powershell
.\scripts\start_web.ps1
```

Abra no navegador:

- `http://127.0.0.1:5000`

Para acessar de outro dispositivo na mesma rede (ex.: celular):

1. Descubra o IP local do PC:
  ```powershell
  ipconfig
  ```
  Use o endereço IPv4 da interface Wi-Fi/Ethernet (ex.: `192.168.0.25`).
2. No celular, abra:
  - `http://SEU_IP:5000` (ex.: `http://192.168.0.25:5000`)
3. Se não abrir, libere a porta 5000 no Firewall do Windows para rede privada.

Observação: a UI web já sobe com `WEB_HOST=0.0.0.0` por padrão para aceitar conexões da rede local.

---

## Comandos de demo

### Simulação concorrente (10 usuários)

```powershell
.\scripts\run_simulation.ps1 -users 10 -resourceId 1 -slot 09:00
```

### Simulação pesada (50 usuários)

```powershell
.\scripts\run_simulation.ps1 -users 50 -resourceId 1 -slot 10:00
```

Saída esperada (recurso com capacidade 1):

- `success_count: 1`
- `failure_count: N-1`
- `conflitos: N-1`

---

## Cenário de concorrência simultânea (critério principal)

Para o mesmo `resource_id + date + slot`, quando dois usuários tentam ao mesmo tempo:

- apenas **1** reserva confirma;
- o segundo recebe `code=CONFLICT` com mensagem "Horário indisponível".

Isso é garantido por transação SQLite com `BEGIN IMMEDIATE` + validação de capacidade no ato da escrita.

### Teste manual em 2 dispositivos (PC + celular)

1. Abra a mesma URL da agenda nos dois dispositivos.
2. Selecione o mesmo recurso e a mesma data.
3. Informe usuários diferentes (ex.: `pc_user` e `mobile_user`).
4. Cliquem em **Agendar** no mesmo horário com diferença mínima.

Resultado esperado para recurso com capacidade 1:

- um dispositivo recebe sucesso;
- o outro recebe conflito (`Horário indisponível`);
- ao atualizar, a disponibilidade do slot permanece consistente (nunca negativa).

---

## Testes

```powershell
python -m unittest discover -s tests -v
```

Inclui:

- testes unitários básicos (`tests/test_booking_unit.py`)
- teste de concorrência (`tests/test_concurrency.py`) validando 1 sucesso + conflitos no mesmo slot

---

## Tolerância a falhas

No middleware cliente (`client/middleware.py`):

- tentativa de descoberta no registry a cada chamada;
- retries automáticos com backoff;
- circuit breaker simples (`CLOSED`, `OPEN`, `HALF_OPEN`).

Se o servidor cair, o cliente retorna erro controlado: `SERVICE_UNAVAILABLE` ou `RPC_ERROR`.

### Alta disponibilidade (primário + backup)

Para demo de failover:

1. Suba `registry`, `start_server.ps1` (primário), `start_server_backup.ps1` (backup) e `start_web.ps1`.
2. Faça reservas normalmente (tráfego distribuído via discovery no registry).
3. Derrube o terminal do servidor primário.
4. Faça nova reserva na UI.

Resultado esperado:

- o middleware tenta novamente e encontra instância ativa;
- a operação continua pelo backup sem travar a UI;
- em caso de indisponibilidade total, retorna erro controlado.

---

## Banco e consistência

- Migração automática na inicialização (`server/db.py`)
- Tabelas:
  - `resources`
  - `reservations(resource_id, date, slot, user_id, status, timestamps, lamport_ts)`
- Índices para lookup e unicidade por usuário no mesmo slot
- Controle de overbooking por lógica transacional (equivalente à restrição de unicidade por slot/capacidade)

---


---

## Checklist de validação final

- [ ] Registry sobe e responde `ping`
- [ ] Servidor registra no registry e envia heartbeat TTL
- [ ] UI carrega recursos e agenda por data
- [ ] Agendamento funciona para horário disponível
- [ ] Dois usuários no mesmo slot simultâneo => 1 sucesso, 1 conflito
- [ ] Disponibilidade nunca fica negativa
- [ ] Se servidor cai, middleware aplica retry/circuit breaker e retorna erro controlado
- [ ] Simulação concorrente imprime `success_count`/`failure_count`/`conflitos`
- [ ] Testes `unittest` passam

---

## Observações para portfólio

- Código organizado por responsabilidades e camadas.
- Demonstra conceitos clássicos de SD: RPC, service discovery, heartbeat/TTL, tolerância a falhas e concorrência.
- Todo texto da UI e documentação está em português-BR.