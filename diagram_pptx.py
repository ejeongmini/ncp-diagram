from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.dml import MSO_LINE_DASH_STYLE
import os, math

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_ICON = os.path.join(BASE_DIR, "icons", "server.png")
LB_ICON = os.path.join(BASE_DIR, "icons", "lb.png")

COLOR_VPC = (180, 180, 180)
COLOR_PUBLIC = (135, 206, 250)
COLOR_PRIVATE = (154, 205, 50)
COLOR_ARROW = (68, 114, 196)
SKIP_USAGE_TYPES = {"LOADB", "NATGW"}

MAX_SLIDE_HEIGHT = Inches(50)  # 파워포인트가 지원하는 한계 근처 (56인치)

def no_shadow(shape):
    shape.shadow.inherit = False

def add_dashed_box(slide, left, top, width, height, label, color_rgb):
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    box.fill.background()
    box.line.color.rgb = RGBColor(*color_rgb)
    box.line.width = Pt(1.5)
    box.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    no_shadow(box)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = Pt(4)
    tf.margin_top = Pt(2)
    tf.text = label
    tf.paragraphs[0].font.size = Pt(11)
    tf.paragraphs[0].font.color.rgb = RGBColor(*color_rgb)
    return box

def add_gray_group_box(slide, left, top, width, height):
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    box.fill.solid()
    box.fill.fore_color.rgb = RGBColor(238, 238, 238)
    box.line.fill.background()
    no_shadow(box)
    return box

def add_down_arrow(slide, left, top, width, height):
    arrow = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, left, top, width, height)
    arrow.fill.solid()
    arrow.fill.fore_color.rgb = RGBColor(*COLOR_ARROW)
    arrow.line.fill.background()
    no_shadow(arrow)
    try:
        arrow.adjustments[0] = 0.2   # 화살표 몸통을 얇게
        arrow.adjustments[1] = 0.2   # 화살표 머리를 짧게
    except Exception:
        pass
    return arrow

def build_pptx(vpc, subnet_list, server_list, lb_groups=None, output_path="output/diagram.pptx"):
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

    # 간격을 촘촘하게 줄임
    icon_size = Inches(0.45)
    lb_icon_size = Inches(0.35)
    server_slot_w = Inches(0.85)
    row_h = Inches(0.85)
    lb_row_h = Inches(0.65)
    subnet_gap = Inches(0.08)
    margin = Inches(0.4)

    slide_width = Inches(13.33)
    vpc_width = slide_width - margin * 2
    subnet_inner_left = margin + Inches(0.3)
    subnet_inner_width = vpc_width - Inches(0.6)
    subnet_center_x = subnet_inner_left + subnet_inner_width / 2

    subnets_to_draw = [
        s for s in subnet_list
        if s["usageType"]["code"] not in SKIP_USAGE_TYPES
        or any(sv["subnetNo"] == s["subnetNo"] for sv in server_list)
    ]
    subnets_to_draw.sort(key=lambda s: 0 if s["subnetType"]["code"] == "PUBLIC" else 1)

    # 1단계: 크기만 먼저 전부 계산 (아직 아무것도 안 그림)
    cols_cache = {}
    subnet_heights = []
    for subnet in subnets_to_draw:
        servers_here = [sv for sv in server_list if sv["subnetNo"] == subnet["subnetNo"]]
        cols = max(1, int(subnet_inner_width / server_slot_w))
        cols_cache[subnet["subnetNo"]] = cols
        rows = math.ceil(len(servers_here) / cols) if servers_here else 0
        body_h = Inches(0.15) + rows * row_h if servers_here else Inches(0.15)
        extra_lb = lb_row_h if subnet["subnetNo"] in subnet_lb else Inches(0)
        subnet_heights.append(extra_lb + Inches(0.3) + body_h)

    n_subnets = len(subnets_to_draw)
    total_subnet_area = sum(subnet_heights) + max(0, n_subnets - 1) * subnet_gap
    vpc_height = Inches(0.4) + total_subnet_area + Inches(0.4)
    slide_height = min(MAX_SLIDE_HEIGHT, max(Inches(7.5), vpc_height + Inches(0.6)))

    # 2단계: 계산된 크기로 프레젠테이션/슬라이드 생성
    prs = Presentation()
    prs.slide_width = slide_width
    prs.slide_height = slide_height
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    add_dashed_box(slide, margin, Inches(0.3), vpc_width, vpc_height,
                    f"{vpc['vpcName']} ({vpc['ipv4CidrBlock']})", COLOR_VPC)

    sy = Inches(0.7)
    server_positions = {}

    for subnet, s_height in zip(subnets_to_draw, subnet_heights):
        is_public = subnet["subnetType"]["code"] == "PUBLIC"
        color = COLOR_PUBLIC if is_public else COLOR_PRIVATE
        cols = cols_cache[subnet["subnetNo"]]

        lb_extra = lb_row_h if subnet["subnetNo"] in subnet_lb else Inches(0)
        subnet_top = sy + lb_extra
        subnet_body_h = s_height - lb_extra

        add_dashed_box(slide, subnet_inner_left, subnet_top, subnet_inner_width,
                        subnet_body_h, subnet["subnetName"], color)

        servers_here = [sv for sv in server_list if sv["subnetNo"] == subnet["subnetNo"]]
        icon_y = subnet_top + Inches(0.3)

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
                    add_gray_group_box(slide, slot_x + Inches(0.03), iy - Inches(0.03),
                                        server_slot_w - Inches(0.06), icon_size + Inches(0.4))

                slide.shapes.add_picture(SERVER_ICON, sx, iy, height=icon_size)
                no_shadow(slide.shapes[-1])
                tb = slide.shapes.add_textbox(slot_x, iy + icon_size, server_slot_w, Inches(0.25))
                tb.text_frame.word_wrap = True
                tb.text_frame.text = server["serverName"]
                tb.text_frame.paragraphs[0].font.size = Pt(7)
                tb.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
                drawn.add(server["serverName"])

                server_positions[server["serverName"]] = (sx + icon_size / 2, iy)

        if subnet["subnetNo"] in subnet_lb:
            for gi in subnet_lb[subnet["subnetNo"]]:
                g = lb_groups[gi]
                target_positions = [server_positions[n] for n in g["servers"] if n in server_positions]
                if not target_positions:
                    continue
                avg_x = sum(p[0] for p in target_positions) / len(target_positions)
                lb_x = avg_x - lb_icon_size / 2
                lb_y = sy

                slide.shapes.add_picture(LB_ICON, lb_x, lb_y, height=lb_icon_size)
                no_shadow(slide.shapes[-1])
                lb_tb = slide.shapes.add_textbox(lb_x - Inches(0.4), lb_y + lb_icon_size, Inches(1.3), Inches(0.2))
                lb_tb.text_frame.text = g["lb_name"]
                lb_tb.text_frame.paragraphs[0].font.size = Pt(7)
                lb_tb.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER

                arrow_top = lb_y + lb_icon_size + Inches(0.18)
                for tx, ty in target_positions:
                    arrow_h = ty - arrow_top
                    if arrow_h > Inches(0.05):
                        add_down_arrow(slide, tx - Inches(0.03), arrow_top, Inches(0.06), arrow_h)

        sy += s_height
        if subnet is not subnets_to_draw[-1]:
            sy += subnet_gap

    prs.save(output_path)
    return output_path