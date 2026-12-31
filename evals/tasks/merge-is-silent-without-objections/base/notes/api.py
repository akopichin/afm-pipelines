PAGE = 20


def list_notes(store, tag=None, page=1):
    if page == 1:
        return [n for n in store if not tag or tag in n["tags"]][:PAGE]
    return store[(page - 1) * PAGE:page * PAGE]
