"""Identical HTTP surface for both independent services; no expert application dependency."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from . import refinement as r


class ScanInput(BaseModel):
    apply: bool = False
    confirm_scope: bool = False


class AdoptInput(BaseModel):
    revision: int


class ManualInput(BaseModel):
    value: dict
    base_revision: int | None = None
    source_revision: int | None = None


def router(repository):
    api = APIRouter(prefix='/api/refinement')

    def call(fn):
        repo = repository()
        try:
            return fn(repo)
        except (KeyError, FileNotFoundError):
            raise HTTPException(404, 'Recipe or refinement not found')
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        finally:
            repo.close()

    @api.get('/summary')
    def summary():
        return call(r.dashboard)

    @api.get('/jobs')
    def jobs():
        return call(lambda repo: [dict(row) for row in repo.connection.execute('SELECT * FROM refinement_jobs ORDER BY created_at DESC LIMIT 1000')])

    @api.post('/scan')
    def scan(body: ScanInput):
        if body.apply and not body.confirm_scope:
            raise HTTPException(409, 'Review dry-run scope and confirm it before enqueueing')
        return call(lambda repo: r.scan(repo, apply=body.apply))

    @api.get('/recipes/{rid}')
    def recipe(rid: str):
        def run(repo):
            if not r.in_scope(repo, rid):
                raise ValueError('Recipe is outside core scope')
            source = repo.latest_for_recipe(rid)['recipe']
            if source is None:
                raise KeyError(rid)
            return {**r.status(repo, source), 'history': r.history(repo, rid)}
        return call(run)

    @api.post('/recipes/{rid}/retry')
    def retry(rid: str):
        def run(repo):
            with repo.atomic():
                source = repo.latest_for_recipe(rid)['recipe']
                if source is None:
                    raise KeyError(rid)
                result = r.enqueue(repo, source, force=True)
                if result is None:
                    raise ValueError('Recipe is deleted or outside core scope')
                return result
        return call(run)

    @api.post('/recipes/{rid}/manual')
    def manual(rid: str, body: ManualInput):
        def run(repo):
            with repo.atomic():
                source = repo.latest_for_recipe(rid)['recipe']
                if source is None or not r.in_scope(repo, rid):
                    raise KeyError(rid)
                if r.deleted(repo, source):
                    raise ValueError('Recipe is deleted')
                old = r.head(repo, rid)
                if (old['revision'] if old else None) != body.base_revision:
                    raise ValueError('Refined version changed')
                if body.source_revision is not None and source.revision.revision != body.source_revision:
                    raise ValueError('Raw source changed while editing')
                ref, _ = r.save_result(repo, source, body.value, method='manual')
                return {'revision': ref.revision, 'key': f'refined|refined:{rid}|{ref.revision}'}
        return call(run)

    @api.post('/recipes/{rid}/adopt')
    def adopt(rid: str, body: AdoptInput):
        return call(lambda repo: r.adopt(repo, rid, body.revision))

    return api
