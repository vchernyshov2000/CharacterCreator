"""Refine the attachment on generated or previously saved male internal meshes."""
import bmesh


def smooth_attachment(obj, base="shaft.base", mid="shaft.mid", tip="shaft.tip"):
    pelvis_group = obj.vertex_groups.get("pelvis")
    base_group = obj.vertex_groups.get(base)
    if pelvis_group is None or base_group is None:
        return 0
    pelvis, root = pelvis_group.index, base_group.index
    chain_groups = [root]
    for name in (mid, tip):
        group = obj.vertex_groups.get(name)
        if group:
            chain_groups.append(group.index)

    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        station = mesh.verts.layers.float.new("attachment_station")
        layer = mesh.verts.layers.deform.active
        if layer is None:
            return 0
        # Only the lengthwise edges crossing from a pelvis ring onto the
        # shaft chain need new samples. Leave the duct walls and caps intact.
        edges = set()
        first_ring = {}
        for edge in mesh.edges:
            a, b = edge.verts
            if a[layer].get(pelvis, 0) < b[layer].get(pelvis, 0):
                a, b = b, a
            if a[layer].get(pelvis, 0) > .95 and b[layer].get(root, 0) > .75:
                edges.add(edge)
                first_ring[b] = edge.calc_length()
        if not edges:
            return 0
        # Spread the change over two original spans. Subdividing just the first
        # span hides the jump in the weights but still stretches the posed mesh.
        for vert, incoming in first_ring.items():
            outgoing = [e for e in vert.link_edges if e not in edges and
                        e.other_vert(vert) not in first_ring and
                        sum(e.other_vert(vert)[layer].get(i, 0) for i in chain_groups) > .95]
            if not outgoing:
                # A shortened, author-edited component may end on this ring.
                vert[station] = 1.
                continue
            length = sum(e.calc_length() for e in outgoing) / len(outgoing)
            vert[station] = incoming / (incoming + length)
            for edge in outgoing:
                edge.other_vert(vert)[station] = 1.
                edges.add(edge)
        bmesh.ops.subdivide_edges(mesh, edges=sorted(edges, key=lambda e: e.index),
                                  cuts=9, use_grid_fill=True)
        for vert in mesh.verts:
            t = vert[station]
            if not 0 < t < 1:
                continue
            row = vert[layer]
            fraction = sum(row.get(index, 0) for index in chain_groups)
            total = fraction + row.get(pelvis, 0)
            if total < 1e-6 or fraction < 1e-6:
                continue
            # Start tangent to the fixed ring, then ease out along the shaft.
            # Concentrating the steepest gradient in the middle pinches the
            # inside of the bend when pelvis and shaft rotate toward each other.
            ramp = .06
            distance = t*t/(2*ramp) if t < ramp else t - ramp/2
            u = distance/(1 - ramp/2)
            blend = u*(2-u)
            for index in chain_groups:
                if index in row:
                    row[index] *= total*blend / fraction
            row[pelvis] = total*(1 - blend)
        mesh.verts.layers.float.remove(station)
        mesh.to_mesh(obj.data)
        obj.data.update()
        return len(edges)
    finally:
        mesh.free()
