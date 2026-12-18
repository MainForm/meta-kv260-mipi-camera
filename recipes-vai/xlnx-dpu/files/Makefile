obj-m := xlnx_dpu.o

.PHONY: all clean modules_install

all:
	$(MAKE) -C $(KERNEL_SRC) M=$(CURDIR) modules

clean:
	$(MAKE) -C $(KERNEL_SRC) M=$(CURDIR) clean

modules_install:
	$(MAKE) -C $(KERNEL_SRC) M=$(CURDIR) modules_install
