"""
Key Specs Configuration
=======================
Defines which spec keys are "key specs" for each category.
These appear as pills on the product detail page.
"""

KEY_SPECS_BY_CATEGORY = {
    'laptops': ['Processor', 'RAM', 'Storage', 'Display', 'Graphics', 'Operating System'],
    'desktops': ['Processor', 'RAM', 'Storage', 'Graphics', 'Operating System'],
    'components': ['Chipset', 'Memory Type', 'Capacity', 'Interface', 'Form Factor', 'Warranty'],
    'monitors': ['Screen Size', 'Resolution', 'Panel Type', 'Refresh Rate', 'Response Time', 'Connectivity'],
    'gaming': ['Connection Type', 'DPI', 'Buttons', 'Interface', 'Compatibility', 'Warranty'],
    'tablets': ['Processor', 'RAM', 'Storage', 'Display', 'Battery', 'Operating System'],
    'cameras': ['Sensor Type', 'Resolution', 'Lens Mount', 'Video', 'Battery Life', 'Weight'],
    'networking': ['Standard', 'Speed', 'Frequency', 'Ports', 'Range', 'Warranty'],
    'ups-ips': ['Capacity', 'Input Voltage', 'Output Voltage', 'Battery Type', 'Backup Time', 'Warranty'],
    'accessories': ['Compatibility', 'Interface', 'Color', 'Warranty'],
    'security': ['Resolution', 'Night Vision', 'Storage', 'Connectivity', 'Weatherproof'],
    'tv-entertainment': ['Screen Size', 'Resolution', 'Smart TV', 'HDR', 'Refresh Rate', 'Warranty'],
    'gadgets': ['Display', 'Battery Life', 'Connectivity', 'Water Resistance', 'Compatibility'],
    'office': ['Type', 'Connectivity', 'Paper Size', 'Speed', 'Warranty'],
    'software': ['License Type', 'Platform', 'Version', 'Users'],
}

KEY_SPEC_ICONS = {
    'Processor': 'cpu', 'CPU': 'cpu', 'Chipset': 'cpu',
    'RAM': 'memory', 'Memory': 'memory', 'Memory Type': 'memory', 'Capacity': 'memory',
    'Storage': 'storage', 'ROM': 'storage', 'Interface': 'storage', 'Form Factor': 'storage',
    'Display': 'monitor', 'Screen Size': 'monitor', 'Resolution': 'monitor',
    'Panel Type': 'monitor', 'Refresh Rate': 'monitor', 'Response Time': 'monitor',
    'HDR': 'monitor', 'Smart TV': 'monitor',
    'Graphics': 'gpu', 'GPU': 'gpu', 'Video': 'gpu',
    'Operating System': 'os', 'OS': 'os', 'Platform': 'os', 'License Type': 'os',
    'Connectivity': 'wifi', 'Standard': 'wifi', 'Frequency': 'wifi',
    'Speed': 'wifi', 'Range': 'wifi', 'Connection Type': 'wifi',
    'Battery': 'battery', 'Battery Life': 'battery', 'Backup Time': 'battery', 'Battery Type': 'battery',
    'Weight': 'weight', 'Dimensions': 'weight',
    'Ports': 'plug', 'USB': 'plug', 'HDMI': 'plug',
    'Input Voltage': 'plug', 'Output Voltage': 'plug',
    'Warranty': 'shield',
    'Sensor Type': 'camera', 'Lens Mount': 'camera', 'Night Vision': 'camera',
    'DPI': 'mouse', 'Buttons': 'mouse',
    'default': 'chip',
}


def get_key_specs(product) -> list:
    """
    Returns list of dicts with key, value, icon for a product.
    Returns empty list if no category or no matching specs.
    """
    if not product.category or not product.specs:
        return []

    category_slug = product.category.slug
    priority_keys = KEY_SPECS_BY_CATEGORY.get(category_slug, [])

    if not priority_keys:
        # Fallback: first 4 specs
        result = []
        for i, (k, v) in enumerate(product.specs.items()):
            if i >= 4:
                break
            if k and v:
                result.append({
                    'key': k,
                    'value': str(v),
                    'icon': KEY_SPEC_ICONS.get(k, KEY_SPEC_ICONS['default'])
                })
        return result

    result = []
    for key in priority_keys:
        value = product.specs.get(key)
        if value and str(value).strip():
            result.append({
                'key': key,
                'value': str(value).strip(),
                'icon': KEY_SPEC_ICONS.get(key, KEY_SPEC_ICONS['default'])
            })
        if len(result) >= 6:
            break

    return result
