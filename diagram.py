from PIL import Image, ImageDraw, ImageFont
import os, math

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_ICON = os.path.join(BASE_DIR, "icons", "server.png")
LB_ICON = os.path.join(BASE_DIR, "icons", "lb.png")

COLOR_VPC = (150, 150, 150)
COLOR_PUBLIC = (70, 160, 230)
COLOR_PRIVATE = (110, 170, 60)
COLOR_ARROW = (68, 114, 196)
COLOR_GROUP_BG = (238, 238, 238)
SKIP_USAGE_TYPES = {"LOADB", "NATGW"}

SCALE = 100  # 1인치 = 100픽셀

def px(inches):
    return int(inches * SCALE)

def draw_dashed_rect(draw, box, color, width=2, dash=6, gap=4):
    x0, y0, x1, y1 = box
    for y in (y0, y1):
        x = x0
        while x < x1:
            draw.line([(x, y), (min(x + dash, x1), y)], fill=color, width=width)
            x += dash + gap
    for x in (x0, x1):
        y = y0
        while y < y1:
            draw.line([(x, y), (x, min(y + dash, y1))], fill=color, width=width)
            y += dash + gap

def draw_thin_arrow(draw, x, y_top, y_bottom, color=COLOR_ARROW, width=2):
    draw.line([(x, y_top), (x, y_bottom)], fill=color, width=width)
    ah = 6
    draw.polygon([(x - ah, y_bottom - ah), (x + ah, y_bottom - ah), (x, y_bottom)], fill=color)

def get_font(size):
    for name in ("malgun.ttf", "arial.ttf", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()

def build_diagram(vpc, subnet_list, server_list, lb_groups=None, output_path="output/diagram"):
    lb_groups = lb_groups or []
    server_to_group = {}
    for gi, g in enumerate(lb_groups):
        for sname in g["servers"]:
            server_to_group[sname] = gi

    subnet_lb = {}
    for subnet in subnet_list:
        names_here = {sv["serverName"] for sv in server_list if sv["subnetNo"] == subnet["subnetNo"]}
        for gi, g in enumerate(lb_groups):
            if names_here & set(g["servers"]):
                subnet_lb.setdefault(subnet["subnetNo"], []).append(gi)

    icon_size, lb_icon_size = 0.45, 0.35
    server_slot_w, row_h, lb_row_h = 0.9, 0.9, 0.7
    subnet_gap, margin = 0.2, 0.4

    canvas_width_in = 13.33
    vpc_width = canvas_width_in - margin * 2
    subnet_inner_left = margin + 0.3
    subnet_inner_width = vpc_width - 0.6
    subnet_center_x = subnet_inner_left + subnet_inner_width / 2

    subnets_to_draw = [
        s for s in subnet_list
        if s["usageType"]["code"] not in SKIP_USAGE_TYPES
        or any(sv["subnetNo"] == s["subnetNo"] for sv in server_list)
    ]
    subnets_to_draw.sort(key=lambda s: 0 if s["subnetType"]["code"] == "PUBLIC" else 1)

    cols_cache, subnet_heights = {}, []
    for subnet in subnets_to_draw:
        servers_here = [sv for sv in server_list if sv["subnetNo"] == subnet["subnetNo"]]
        cols = max(1, int(subnet_inner_width / server_slot_w))
        cols_cache[subnet["subnetNo"]] = cols
        rows = math.ceil(len(servers_here) / cols) if servers_here else 0
        body_h = 0.15 + rows * row_h if servers_here else 0.15
        extra_lb = lb_row_h if subnet["subnetNo"] in subnet_lb else 0
        subnet_heights.append(extra_lb + 0.3 + body_h)

    n_subnets = len(subnets_to_draw)
    total_subnet_area = sum(subnet_heights) + max(0, n_subnets - 1) * subnet_gap
    vpc_height = 0.4 + total_subnet_area + 0.4
    canvas_height_in = vpc_height + 0.6

    img = Image.new("RGB", (px(canvas_width_in), px(canvas_height_in)), "white")
    draw = ImageDraw.Draw(img)
    font_label, font_small = get_font(14), get_font(11)

    draw_dashed_rect(draw, (px(margin), px(0.3), px(margin + vpc_width), px(0.3 + vpc_height)), COLOR_VPC)
    draw.text((px(margin) + 6, px(0.3) + 3), f"{vpc['vpcName']} ({vpc['ipv4CidrBlock']})", fill=COLOR_VPC, font=font_label)

    sy = 0.7
    server_positions = {}
    server_icon_img = Image.open(SERVER_ICON).convert("RGBA")
    lb_icon_img = Image.open(LB_ICON).convert("RGBA")

    for subnet, s_height in zip(subnets_to_draw, subnet_heights):
        is_public = subnet["subnetType"]["code"] == "PUBLIC"
        color = COLOR_PUBLIC if is_public else COLOR_PRIVATE
        cols = cols_cache[subnet["subnetNo"]]

        lb_extra = lb_row_h if subnet["subnetNo"] in subnet_lb else 0
        subnet_top = sy + lb_extra
        subnet_body_h = s_height - lb_extra

        draw_dashed_rect(draw, (px(subnet_inner_left), px(subnet_top),
                                 px(subnet_inner_left + subnet_inner_width), px(subnet_top + subnet_body_h)), color)
        draw.text((px(subnet_inner_left) + 6, px(subnet_top) + 3), subnet["subnetName"], fill=color, font=font_label)

        servers_here = [sv for sv in server_list if sv["subnetNo"] == subnet["subnetNo"]]
        icon_y = subnet_top + 0.3
        drawn = set()
        rows_list = [servers_here[i:i + cols] for i in range(0, len(servers_here), cols)]

        for row_i, row_servers in enumerate(rows_list):
            row_width = len(row_servers) * server_slot_w
            row_start_x = subnet_center_x - row_width / 2
            iy = icon_y + row_i * row_h

            for j, server in enumerate(row_servers):
                slot_x = row_start_x + j * server_slot_w
                sx = slot_x + (server_slot_w - icon_size) / 2

                gi = server_to_group.get(server["serverName"])
                if gi is not None and server["serverName"] not in drawn:
                    gb = (px(slot_x + 0.03), px(iy - 0.03), px(slot_x + server_slot_w - 0.03), px(iy + icon_size + 0.4))
                    draw.rectangle(gb, fill=COLOR_GROUP_BG)

                icon_resized = server_icon_img.resize((px(icon_size), px(icon_size)))
                img.paste(icon_resized, (px(sx), px(iy)), icon_resized)

                text = server["serverName"]
                tw = draw.textlength(text, font=font_small)
                draw.text((px(slot_x + server_slot_w / 2) - tw / 2, px(iy + icon_size) + 2), text, fill="black", font=font_small)

                drawn.add(server["serverName"])
                server_positions[server["serverName"]] = (sx + icon_size / 2, iy)

        if subnet["subnetNo"] in subnet_lb:
            for gi in subnet_lb[subnet["subnetNo"]]:
                g = lb_groups[gi]
                target_positions = [server_positions[n] for n in g["servers"] if n in server_positions]
                if not target_positions:
                    continue
                avg_x = sum(p[0] for p in target_positions) / len(target_positions)
                lb_x, lb_y = avg_x - lb_icon_size / 2, sy

                lb_resized = lb_icon_img.resize((px(lb_icon_size), px(lb_icon_size)))
                img.paste(lb_resized, (px(lb_x), px(lb_y)), lb_resized)

                text = g["lb_name"]
                tw = draw.textlength(text, font=font_small)
                draw.text((px(avg_x) - tw / 2, px(lb_y + lb_icon_size) + 2), text, fill="black", font=font_small)

                arrow_top = lb_y + lb_icon_size + 0.18
                for tx, ty in target_positions:
                    if ty - arrow_top > 0.05:
                        draw_thin_arrow(draw, px(tx), px(arrow_top), px(ty))

        sy += s_height
        if subnet is not subnets_to_draw[-1]:
            sy += subnet_gap

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    final_path = output_path + ".png"
    img.save(final_path)
    return final_path