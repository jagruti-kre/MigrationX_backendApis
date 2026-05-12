var kvmName = context.getVariable("request.queryparam.kvm_name");
var keys = context.getVariable("request.queryparam.keys");
var kvmData = {};

if (keys && kvmName) {
    var keyArray = keys.split(",");
    for (var i = 0; i < keyArray.length; i++) {
        var key = keyArray[i].trim();
        try {
            var value = context.getKeyValueMapValue(kvmName, key);
            kvmData[key] = value || "";
        } catch (e) {
            kvmData[key] = "ERROR: " + e.message;
        }
    }
}

context.setVariable("response.content", JSON.stringify({
    kvm_name: kvmName,
    encrypted: true,
    values: kvmData
}));
context.setVariable("response.header.Content-Type", "application/json");
