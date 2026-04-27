#!/usr/bin/env sh
set -eu

exec taskiq worker runtime.orchestration.jobs:backup_queue
