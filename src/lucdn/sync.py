"""Publish JSON changes from a configured Git checkout."""

from lucdn.config import Connection, load, save
from lucdn.git import GitCheckout


def _check_history(name: str, data: Connection, checkout: GitCheckout, head: str, remote_head: str) -> None:
    pending = data.get("pending")

    if pending and pending != head:
        if head != remote_head:
            raise ValueError("HEAD changed after an unfinished publication; inspect the checkout manually")

        data.pop("pending")
        save(name, data)
        pending = None

    if not pending and not checkout.is_ancestor(head, remote_head):
        raise ValueError("Local commits were not created by LuCDN; inspect the checkout manually")


def sync(name: str) -> None:
    data = load(name)
    checkout = GitCheckout(data["path"])

    with checkout.lock():
        data = load(name)

        if data["path"] != str(checkout.path):
            raise ValueError("Configured checkout changed during synchronization; retry")

        checkout.validate(data)
        head = checkout.head()
        remote_head = checkout.fetch(data["branch"])

        _check_history(name, data, checkout, head, remote_head)

        commit = checkout.commit_json(head)

        if commit:
            head = commit
            data["pending"] = head
            save(name, data)

        if head != remote_head and not checkout.is_ancestor(remote_head, head):
            head = checkout.rebase(remote_head)

            if "pending" in data:
                data["pending"] = head
                save(name, data)

        if head != remote_head:
            checkout.push(head, data["branch"])

        data.pop("pending", None)
        save(name, data)

        print(f"Synchronized {name}")
