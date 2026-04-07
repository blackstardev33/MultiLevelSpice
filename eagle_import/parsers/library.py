import xml.etree.ElementTree as ET


def _description_text(element):
    description = element.find("description")
    if description is None:
        return ""
    return "".join(description.itertext()).strip()


def parse_lbr(path):
    tree = ET.parse(path)
    root = tree.getroot()

    packages = [
        {"name": package.get("name", "")}
        for package in root.findall(".//packages/package")
        if package.get("name")
    ]
    symbols = [
        {"name": symbol.get("name", "")}
        for symbol in root.findall(".//symbols/symbol")
        if symbol.get("name")
    ]

    devicesets = []
    for deviceset in root.findall(".//devicesets/deviceset"):
        deviceset_data = {
            "name": deviceset.get("name", ""),
            "prefix": deviceset.get("prefix", ""),
            "uservalue": deviceset.get("uservalue", "no").lower() == "yes",
            "description": _description_text(deviceset),
            "devices": [],
        }
        for device in deviceset.findall("./devices/device"):
            device_data = {
                "name": device.get("name", ""),
                "package": device.get("package", ""),
                "connects": [],
                "attributes": [],
            }
            for connect in device.findall("./connects/connect"):
                device_data["connects"].append(
                    {
                        "gate": connect.get("gate", ""),
                        "pin": connect.get("pin", ""),
                        "pad": connect.get("pad", ""),
                    }
                )
            for technology in device.findall("./technologies/technology"):
                technology_name = technology.get("name", "")
                for attribute in technology.findall("./attribute"):
                    device_data["attributes"].append(
                        {
                            "technology_name": technology_name,
                            "name": attribute.get("name", ""),
                            "value": attribute.get("value", ""),
                        }
                    )
            deviceset_data["devices"].append(device_data)
        if deviceset_data["name"]:
            devicesets.append(deviceset_data)

    return {
        "packages": packages,
        "symbols": symbols,
        "devicesets": devicesets,
    }
