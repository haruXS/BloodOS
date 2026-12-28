# QEMU polling NVMe transport

This original Blood driver is intentionally limited to a dedicated QEMU virtual
NVMe disk. It requires CPUID's hypervisor bit, PCI ID 1b36:0010 and class 010802.
It rejects multiple matching controllers. A single 64-bit memory BAR must lie
between 256 MiB and the lower canonical address limit. The selected 64 KiB MMIO
aperture is mapped supervisor-only with the existing device mapping function.
No disk exists by default: scripts/run-qemu.sh adds one only when DATA_IMAGE is
an explicitly supplied regular image file; it rejects devices and symlinks.

Controller initialization enables PCI memory/bus mastering, disables the
controller, configures 16-entry admin queues and enables 64-byte SQ / 16-byte CQ
entries. It sends Identify Controller before creating any IO queues or issuing
namespace IO. The complete 20-byte serial must be `BLOODOS-DATA` padded with
spaces. Identify Namespace 1 must describe 512-byte LBAs with no metadata and
between 2048 and 134217728 sectors (64 GiB). Only then are IO queues created and
capacity published. A wrong serial can receive controller reset and Identify,
but cannot receive namespace reads, writes or flushes.

The public API is nvme_init() -> sector count (zero on rejection),
nvme_read(lba,ptr) / nvme_write(lba,ptr) -> bool for one 512-byte sector, and
nvme_flush() -> bool. Each IO verifies initialized capacity and the LBA bound.
There is one synchronous queue pair and one aligned bounce page; calls must be
serialized by the kernel. Command IDs and completion status are checked.
Every readiness or queue wait is bounded by two million polling iterations.
Timeout or command failure latches the transport failed until reinitialization;
there are no retries or implicit formatting. Flush waits for completion.

NVMe transport permits writes only after all controller and namespace gates
succeed. BloodFS independently requires the dedicated GPT type and a validated
checksummed existing snapshot before exposing mutations. Transport alone does
not validate GPT. The run script never opens a physical device as DATA_IMAGE.
The 32 KiB NVMe DMA BSS arena and all BloodFS BSS buffers are separately aligned
and do not alias boot scratch, xHCI storage or each other.
