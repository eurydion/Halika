# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Organizers (hosts):** anyone running an event for the general public: meetups, workshops, org events, community gatherings. They create the event on a laptop, share one link (often through chat apps), watch registrations come in, and run the door on event day.
- **Participants (guests):** members of the public who open a shared link, usually on a phone, register in under a minute, and show a QR ticket at the entrance.
- **Door staff:** volunteers using a phone (camera) or a laptop with a USB scanner at a busy entrance, often in mixed or dim lighting. They only know the check-in link and a PIN.

## Product Purpose

Halika ("come" in Tagalog) handles event registration, sends QR tickets, and runs check-in from one app. Success means an organizer can go from nothing to a shareable event page in minutes, a guest can register and hold a ticket without creating an account, and the door moves quickly with clear results for every scan.

## Positioning

A Luma-style flow cut down to what a small organizer needs: one event page, one form, one ticket, one scanner. No accounts for guests, no app installs for staff.

## Operating Context

- Registration requires Full Name, Email, Organization and Contact Number (confirmed: all four stay required).
- Tickets are signed QR codes (`HALIKA:<event>:<attendee>.<sig>`), emailed and shown on screen right after registration.
- Check-in runs at `/e/<slug>/checkin`, protected by a per-event PIN; the event owner, when signed in, does not need the PIN.
- Stack: FastAPI + SQLite + plain HTML/CSS/vanilla JS. No build step, no framework.

## Capabilities and Constraints

- Multi-event, per-organizer ownership; events can be draft, published, or archived.
- Optional capacity, enforced at registration.
- Email via console (dev) or SMTP.
- Cover image is a URL (no uploads); events without one get a generated cover.

## Brand Commitments

- Name: Halika. User explicitly referenced luma.com as the experience benchmark.

## Evidence on Hand

- No testimonials, customer logos or usage numbers exist. Do not invent them.

## Product Principles

1. One link per event; everything a guest needs lives on that page.
2. Show the ticket immediately. Email is a backup, not the only delivery.
3. The organizer always knows the next step: share, watch, check in.
4. Door results must read in under a second at arm's length.
5. Simple beats complete: fewer fields, fewer pages, fewer choices.
