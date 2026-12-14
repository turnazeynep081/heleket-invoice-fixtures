-- Storage for the fulfilment path. Constraints are deliberately tight: the
-- handler must not be able to write a row the resume query cannot trust.

create table heleket_webhook_events (
  event_id        text not null primary key,
  order_id        text not null check (length(trim(order_id)) > 0),
  payment_status  text not null check (length(trim(payment_status)) > 0),
  is_final        integer not null check (is_final in (0, 1)),
  txid            text,
  merchant_amount text check (merchant_amount is null or merchant_amount glob '[0-9]*'),
  delivered_at    text not null default (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

create index heleket_webhook_events_order on heleket_webhook_events (order_id);

-- Every arrival, verbatim. A resend keeps its own row here even though the
-- normalised table above holds one row per event identity, so a delivery can be
-- re-verified and conflicting content can be compared after the fact.
create table heleket_webhook_deliveries (
  event_id        text not null,
  order_id        text not null,
  payment_status  text not null,
  is_final        integer not null check (is_final in (0, 1)),
  txid            text,
  merchant_amount text,
  sign            text not null,
  raw_body        text not null,
  delivered_at    text not null default (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  primary key (event_id, delivered_at)
);

-- Filled by a trusted verification process, never by the public webhook path.
-- A signed `paid` event is an assertion; this row is the independent confirmation.
create table heleket_verified_payments (
  order_id   text not null primary key,
  payer_txid text not null unique,
  payout_txid text unique,
  verified_at text not null default (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

create table heleket_fulfilment (
  order_id     text not null primary key check (length(trim(order_id)) > 0),
  state        text not null default 'claimed' check (state in ('claimed', 'done')),
  claimed_at   text not null default (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
  fulfilled_at text,
  attempts     integer not null default 0,
  last_error   text,
  -- 'done' means the goods are out, so it must carry the time it happened
  check (state = 'claimed' or fulfilled_at is not null)
);

-- resume list after a crash: claimed, never marked done
create index heleket_fulfilment_stuck
  on heleket_fulfilment (claimed_at) where state = 'claimed';
