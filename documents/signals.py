"""Deletes the old file from disk when its record is deleted or gets a new file."""
from django.db import models, transaction
from django.db.models.signals import post_delete, post_init, post_save
from django.dispatch import receiver


def file_fields(instance):
    return [f for f in instance._meta.concrete_fields if isinstance(f, models.FileField)] if instance._meta.app_label in ("accounts", "documents", "placements") else []


def remember(instance):
    # __dict__ is used so that fields left out with .only() or .defer() are not loaded here
    instance._old_files = {f.name: (instance.__dict__[f.attname].name if hasattr(instance.__dict__[f.attname], "name") else instance.__dict__[f.attname]) for f in file_fields(instance) if f.attname in instance.__dict__}


def remove(field, name):
    if name:
        transaction.on_commit(lambda: field.storage.delete(name))      # only once the database change is certain


@receiver(post_init)
def on_load(sender, instance, **kwargs):
    if file_fields(instance):
        remember(instance)


@receiver(post_save)
def on_save(sender, instance, **kwargs):
    if not file_fields(instance):
        return
    for f in file_fields(instance):
        old = getattr(instance, "_old_files", {}).get(f.name)
        if old and old != getattr(instance, f.attname).name:
            remove(f, old)
    remember(instance)


@receiver(post_delete)
def on_delete(sender, instance, **kwargs):
    for f in file_fields(instance):
        remove(f, getattr(instance, f.attname).name)
