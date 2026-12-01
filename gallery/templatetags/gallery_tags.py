from django import template

register = template.Library()

# Row height for the justified layout, by how many photos fit across a wide screen.
ROW_HEIGHTS = {2: 340, 3: 270, 4: 220, 5: 190, 6: 160}


@register.filter
def row_height(columns):
    return ROW_HEIGHTS.get(columns, 220)


@register.simple_tag
def ratio(photo):
    """Width over height, as CSS wants it — '1.5000', never '1,5' whatever the locale."""
    if not photo.width or not photo.height:
        return '1.3333'
    return f'{photo.width / photo.height:.4f}'
